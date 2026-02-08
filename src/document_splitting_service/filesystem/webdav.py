"""
WebDAV filesystem implementation.

Provides filesystem operations for WebDAV servers (Nextcloud, ownCloud, etc.),
implementing the FilesystemStrategy protocol.
"""

import asyncio
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import aiohttp
import defusedxml.ElementTree as ET


class WebDAVFilesystem:
    """
    WebDAV filesystem implementation of FilesystemStrategy.

    This class provides async filesystem operations for WebDAV servers,
    commonly used with Nextcloud, ownCloud, and other cloud storage solutions.

    Attributes:
        base_url: WebDAV server base URL
        username: WebDAV username
        password: WebDAV password
        webdav_path: WebDAV path prefix (e.g., "/remote.php/dav/files")
        verify_ssl: Whether to verify SSL certificates
    """

    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        webdav_path: str = "/remote.php/dav/files",
        verify_ssl: bool = True,
    ) -> None:
        """
        Initialize WebDAVFilesystem.

        Args:
            base_url: WebDAV server URL (e.g., "https://cloud.example.com")
            username: WebDAV username
            password: WebDAV password
            webdav_path: WebDAV path prefix
            verify_ssl: Whether to verify SSL certificates
        """
        self._base_url = base_url.rstrip("/")
        self._username = username
        self._password = password
        self._webdav_path = webdav_path.rstrip("/")
        self._verify_ssl = verify_ssl
        self.filesystem_type = "webdav"

        # Create session with authentication
        self._auth = aiohttp.BasicAuth(username, password)
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None:
            connector = aiohttp.TCPConnector(ssl=self._verify_ssl)
            self._session = aiohttp.ClientSession(auth=self._auth, connector=connector)
        return self._session

    async def cleanup(self) -> None:
        """Close the aiohttp session."""
        if self._session:
            await self._session.close()
            self._session = None

    def _build_url(self, path: str) -> str:
        """Build full WebDAV URL from path."""
        # Clean path
        path = path.strip("/")
        if not path:
            path = ""

        # Build full URL
        url = f"{self._base_url}{self._webdav_path}/{self._username}/{path}"
        return url

    async def _propfind(self, path: str, depth: str = "0") -> Any | None:
        """
        Send PROPFIND request to get resource properties.

        Args:
            path: Resource path
            depth: PROPFIND depth (0, 1, or infinity)

        Returns:
            Parsed XML response or None if not found
        """
        session = await self._get_session()
        url = self._build_url(path)

        headers = {"Depth": depth, "Content-Type": "application/xml"}

        # Basic PROPFIND request body
        body = """<?xml version="1.0" encoding="UTF-8"?>
        <d:propfind xmlns:d="DAV:">
            <d:prop>
                <d:resourcetype/>
                <d:getcontentlength/>
                <d:getlastmodified/>
            </d:prop>
        </d:propfind>"""

        try:
            async with session.request("PROPFIND", url, headers=headers, data=body) as response:
                if response.status == 404:
                    return None
                elif response.status in [207, 200]:  # Multi-status or OK
                    text = await response.text()
                    return ET.fromstring(text)
                else:
                    response.raise_for_status()
        except aiohttp.ClientError as e:
            raise ConnectionError(f"WebDAV request failed: {e}")

        return None

    async def exists(self, path: str) -> bool:
        """Check if path exists."""
        result = await self._propfind(path)
        return result is not None

    async def is_file(self, path: str) -> bool:
        """Check if path is a file."""
        result = await self._propfind(path)
        if result is None:
            return False

        # Parse WebDAV response
        namespaces = {"d": "DAV:"}
        for response in result.findall(".//d:response", namespaces):
            resourcetype = response.find(".//d:resourcetype", namespaces)
            if resourcetype is not None:
                collection = resourcetype.find("d:collection", namespaces)
                return collection is None  # It's a file if not a collection

        return False

    async def is_directory(self, path: str) -> bool:
        """Check if path is a directory."""
        result = await self._propfind(path)
        if result is None:
            return False

        # Parse WebDAV response
        namespaces = {"d": "DAV:"}
        for response in result.findall(".//d:response", namespaces):
            resourcetype = response.find(".//d:resourcetype", namespaces)
            if resourcetype is not None:
                collection = resourcetype.find("d:collection", namespaces)
                return collection is not None  # It's a directory if it's a collection

        return False

    async def list_directory(self, path: str, pattern: str | None = None) -> list[str]:
        """List directory contents."""
        result = await self._propfind(path, depth="1")
        if result is None:
            raise FileNotFoundError(f"Directory not found: {path}")

        files = []
        namespaces = {"d": "DAV:"}

        # Parse responses
        for response in result.findall(".//d:response", namespaces):
            href = response.find("d:href", namespaces)
            if href is not None and href.text:
                # Extract filename from href
                href_path = urlparse(href.text).path
                # Remove base path to get relative name
                base_path = self._build_url(path).replace(self._base_url, "")
                if href_path != base_path and href_path != base_path + "/":
                    filename = Path(href_path).name
                    if filename:
                        files.append(filename)

        # Apply pattern filter if provided
        if pattern:
            import fnmatch

            files = [f for f in files if fnmatch.fnmatch(f, pattern)]

        return files

    async def read_bytes(self, path: str) -> bytes:
        """Read file as bytes."""
        session = await self._get_session()
        url = self._build_url(path)

        try:
            async with session.request("GET", url) as response:
                if response.status == 404:
                    raise FileNotFoundError(f"File not found: {path}")
                elif response.status == 401:
                    raise PermissionError("Unauthorized")
                response.raise_for_status()
                result: bytes = await response.read()
                return result
        except aiohttp.ClientError as e:
            raise ConnectionError(f"WebDAV request failed: {e}")

    async def read_text(self, path: str, encoding: str = "utf-8") -> str:
        """Read file as text."""
        data = await self.read_bytes(path)
        return data.decode(encoding)

    async def write_bytes(self, path: str, data: bytes) -> int:
        """Write bytes to file."""
        session = await self._get_session()
        url = self._build_url(path)

        # Ensure parent directory exists (WebDAV may require this)
        parent = str(Path(path).parent)
        if parent and parent != ".":
            await self.create_directory(parent)

        try:
            async with session.request("PUT", url, data=data) as response:
                if response.status == 401:
                    raise PermissionError("Unauthorized")
                response.raise_for_status()
                return len(data)
        except aiohttp.ClientError as e:
            raise OSError(f"WebDAV write failed: {e}")

    async def write_text(self, path: str, content: str, encoding: str = "utf-8") -> int:
        """Write text to file."""
        data = content.encode(encoding)
        return await self.write_bytes(path, data)

    async def copy(self, source: str, destination: str) -> None:
        """Copy file from source to destination."""
        session = await self._get_session()
        src_url = self._build_url(source)
        dst_url = self._build_url(destination)

        headers = {"Destination": dst_url, "Overwrite": "T"}

        try:
            async with session.request("COPY", src_url, headers=headers) as response:
                if response.status == 404:
                    raise FileNotFoundError(f"Source file not found: {source}")
                elif response.status == 401:
                    raise PermissionError("Unauthorized")
                response.raise_for_status()
        except aiohttp.ClientError as e:
            raise OSError(f"WebDAV copy failed: {e}")

    async def move(self, source: str, destination: str) -> None:
        """Move file from source to destination."""
        session = await self._get_session()
        src_url = self._build_url(source)
        dst_url = self._build_url(destination)

        headers = {"Destination": dst_url, "Overwrite": "T"}

        try:
            async with session.request("MOVE", src_url, headers=headers) as response:
                if response.status == 404:
                    raise FileNotFoundError(f"Source file not found: {source}")
                elif response.status == 401:
                    raise PermissionError("Unauthorized")
                response.raise_for_status()
        except aiohttp.ClientError as e:
            raise OSError(f"WebDAV move failed: {e}")

    async def delete(self, path: str) -> None:
        """Delete file or directory."""
        session = await self._get_session()
        url = self._build_url(path)

        try:
            async with session.request("DELETE", url) as response:
                if response.status == 404:
                    raise FileNotFoundError(f"Path not found: {path}")
                elif response.status == 401:
                    raise PermissionError("Unauthorized")
                response.raise_for_status()
        except aiohttp.ClientError as e:
            raise OSError(f"WebDAV delete failed: {e}")

    async def delete_tree(self, path: str) -> None:
        """Recursively delete directory tree."""
        # WebDAV DELETE on a collection deletes recursively
        await self.delete(path)

    async def create_directory(self, path: str, parents: bool = True) -> None:
        """Create directory."""
        session = await self._get_session()

        if parents:
            # Create parent directories if needed
            parts = Path(path).parts
            for i in range(1, len(parts) + 1):
                partial_path = "/".join(parts[:i])
                if not await self.exists(partial_path):
                    url = self._build_url(partial_path)
                    try:
                        async with session.request("MKCOL", url) as response:
                            if response.status not in [201, 405]:  # 405 means already exists
                                response.raise_for_status()
                    except aiohttp.ClientError as e:
                        raise OSError(f"WebDAV mkdir failed: {e}")
        else:
            url = self._build_url(path)
            if await self.exists(path):
                raise FileExistsError(f"Directory already exists: {path}")

            try:
                async with session.request("MKCOL", url) as response:
                    if response.status == 401:
                        raise PermissionError("Unauthorized")
                    response.raise_for_status()
            except aiohttp.ClientError as e:
                raise OSError(f"WebDAV mkdir failed: {e}")

    async def get_size(self, path: str) -> int:
        """Get file size in bytes."""
        result = await self._propfind(path)
        if result is None:
            raise FileNotFoundError(f"File not found: {path}")

        namespaces = {"d": "DAV:"}
        for response in result.findall(".//d:response", namespaces):
            size_elem = response.find(".//d:getcontentlength", namespaces)
            if size_elem is not None and size_elem.text:
                return int(size_elem.text)

        return 0

    async def get_modified_time(self, path: str) -> float:
        """Get modification time as timestamp."""
        result = await self._propfind(path)
        if result is None:
            raise FileNotFoundError(f"File not found: {path}")

        namespaces = {"d": "DAV:"}
        for response in result.findall(".//d:response", namespaces):
            mtime_elem = response.find(".//d:getlastmodified", namespaces)
            if mtime_elem is not None and mtime_elem.text:
                # Parse HTTP date to timestamp
                from email.utils import parsedate_to_datetime

                dt = parsedate_to_datetime(mtime_elem.text)
                timestamp: float = dt.timestamp()
                return timestamp

        return 0.0

    def get_absolute_path(self, path: str) -> str:
        """Convert relative path to absolute WebDAV URL."""
        return self._build_url(path)

    def join_paths(self, *parts: str) -> str:
        """Join path components."""
        if not parts:
            return ""

        # Clean and join parts
        clean_parts = [p.strip("/") for p in parts if p]
        return "/".join(clean_parts)

    def __del__(self) -> None:
        """Cleanup on deletion."""
        if self._session and not self._session.closed:
            asyncio.create_task(self.cleanup())
