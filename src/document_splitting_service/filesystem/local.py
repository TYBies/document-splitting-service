"""
Local filesystem implementation.

Provides filesystem operations for local disk storage,
implementing the FilesystemStrategy protocol.
"""

import asyncio
import glob
import shutil
from pathlib import Path


class LocalFilesystem:
    """
    Local filesystem implementation of FilesystemStrategy.

    This class provides async filesystem operations for local disk storage,
    wrapping synchronous Path operations in thread pool executors for
    non-blocking I/O.

    Attributes:
        base_path: Base directory for all operations (absolute path)
    """

    def __init__(self, base_path: str | None = None) -> None:
        """
        Initialize LocalFilesystem.

        Args:
            base_path: Base directory for operations (default: current directory)
        """
        self._base_path = Path(base_path) if base_path else Path.cwd()
        self._base_path = self._base_path.resolve()
        self.filesystem_type = "local"

    def _resolve_path(self, path: str) -> Path:
        """
        Resolve path relative to base directory.

        Args:
            path: Relative or absolute path

        Returns:
            Resolved Path object
        """
        p = Path(path)
        if p.is_absolute():
            return p
        return (self._base_path / p).resolve()

    async def exists(self, path: str) -> bool:
        """Check if path exists."""
        resolved = self._resolve_path(path)
        return await asyncio.to_thread(resolved.exists)

    async def is_file(self, path: str) -> bool:
        """Check if path is a file."""
        resolved = self._resolve_path(path)
        return await asyncio.to_thread(resolved.is_file)

    async def is_directory(self, path: str) -> bool:
        """Check if path is a directory."""
        resolved = self._resolve_path(path)
        return await asyncio.to_thread(resolved.is_dir)

    async def list_directory(self, path: str, pattern: str | None = None) -> list[str]:
        """
        List directory contents with optional glob pattern.

        Args:
            path: Directory path
            pattern: Optional glob pattern

        Returns:
            List of filenames (not full paths)
        """
        resolved = self._resolve_path(path)

        if not await self.exists(path):
            raise FileNotFoundError(f"Directory not found: {path}")

        if not await self.is_directory(path):
            raise NotADirectoryError(f"Not a directory: {path}")

        if pattern:
            # Use glob pattern
            glob_path = resolved / pattern
            matches = await asyncio.to_thread(glob.glob, str(glob_path))
            # Return just filenames
            return [Path(m).name for m in matches]
        else:
            # List all files
            items = await asyncio.to_thread(list, resolved.iterdir())
            return [item.name for item in items]

    async def read_bytes(self, path: str) -> bytes:
        """Read file as bytes."""
        resolved = self._resolve_path(path)

        if not await self.exists(path):
            raise FileNotFoundError(f"File not found: {path}")

        return await asyncio.to_thread(resolved.read_bytes)

    async def read_text(self, path: str, encoding: str = "utf-8") -> str:
        """Read file as text."""
        resolved = self._resolve_path(path)

        if not await self.exists(path):
            raise FileNotFoundError(f"File not found: {path}")

        return await asyncio.to_thread(resolved.read_text, encoding=encoding)

    async def write_bytes(self, path: str, data: bytes) -> int:
        """Write bytes to file."""
        resolved = self._resolve_path(path)

        # Ensure parent directory exists
        parent = resolved.parent
        await asyncio.to_thread(parent.mkdir, parents=True, exist_ok=True)

        await asyncio.to_thread(resolved.write_bytes, data)
        return len(data)

    async def write_text(self, path: str, content: str, encoding: str = "utf-8") -> int:
        """Write text to file."""
        resolved = self._resolve_path(path)

        # Ensure parent directory exists
        parent = resolved.parent
        await asyncio.to_thread(parent.mkdir, parents=True, exist_ok=True)

        # Convert to bytes to get accurate byte count
        data = content.encode(encoding)
        await asyncio.to_thread(resolved.write_text, content, encoding=encoding)
        return len(data)

    async def copy(self, source: str, destination: str) -> None:
        """Copy file from source to destination."""
        src_resolved = self._resolve_path(source)
        dst_resolved = self._resolve_path(destination)

        if not await self.exists(source):
            raise FileNotFoundError(f"Source file not found: {source}")

        # Ensure destination directory exists
        dst_parent = dst_resolved.parent
        await asyncio.to_thread(dst_parent.mkdir, parents=True, exist_ok=True)

        await asyncio.to_thread(shutil.copy2, src_resolved, dst_resolved)

    async def move(self, source: str, destination: str) -> None:
        """Move file from source to destination."""
        src_resolved = self._resolve_path(source)
        dst_resolved = self._resolve_path(destination)

        if not await self.exists(source):
            raise FileNotFoundError(f"Source file not found: {source}")

        # Ensure destination directory exists
        dst_parent = dst_resolved.parent
        await asyncio.to_thread(dst_parent.mkdir, parents=True, exist_ok=True)

        await asyncio.to_thread(shutil.move, str(src_resolved), str(dst_resolved))

    async def delete(self, path: str) -> None:
        """Delete file or empty directory."""
        resolved = self._resolve_path(path)

        if not await self.exists(path):
            raise FileNotFoundError(f"Path not found: {path}")

        if await self.is_file(path):
            await asyncio.to_thread(resolved.unlink)
        else:
            # For directory, use rmdir (only works if empty)
            await asyncio.to_thread(resolved.rmdir)

    async def delete_tree(self, path: str) -> None:
        """Recursively delete directory tree."""
        resolved = self._resolve_path(path)

        if not await self.exists(path):
            raise FileNotFoundError(f"Path not found: {path}")

        await asyncio.to_thread(shutil.rmtree, resolved)

    async def create_directory(self, path: str, parents: bool = True) -> None:
        """Create directory, optionally creating parents."""
        resolved = self._resolve_path(path)

        if await self.exists(path):
            if not parents:
                raise FileExistsError(f"Directory already exists: {path}")
            return

        await asyncio.to_thread(resolved.mkdir, parents=parents, exist_ok=parents)

    async def get_size(self, path: str) -> int:
        """Get file size in bytes."""
        resolved = self._resolve_path(path)

        if not await self.exists(path):
            raise FileNotFoundError(f"File not found: {path}")

        stat = await asyncio.to_thread(resolved.stat)
        return stat.st_size

    async def get_modified_time(self, path: str) -> float:
        """Get modification time as timestamp."""
        resolved = self._resolve_path(path)

        if not await self.exists(path):
            raise FileNotFoundError(f"File not found: {path}")

        stat = await asyncio.to_thread(resolved.stat)
        return stat.st_mtime

    def get_absolute_path(self, path: str) -> str:
        """Convert relative path to absolute path."""
        resolved = self._resolve_path(path)
        return str(resolved)

    def join_paths(self, *parts: str) -> str:
        """Join path components."""
        if not parts:
            return ""

        # Start with first part
        result = Path(parts[0])

        # Join remaining parts
        for part in parts[1:]:
            result = result / part

        return str(result)
