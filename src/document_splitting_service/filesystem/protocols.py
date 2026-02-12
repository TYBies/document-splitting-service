"""
Filesystem Strategy Protocol.

Defines the interface for pluggable filesystem backends following SOLID principles.
This allows seamless switching between local, WebDAV, network, and cloud storage.
"""

from typing import Protocol, runtime_checkable


@runtime_checkable
class FilesystemStrategy(Protocol):
    """
    Protocol defining the interface for filesystem operations.

    All implementations must provide these methods to ensure
    pluggable storage backends following SOLID principles.

    This protocol follows:
    - Single Responsibility: Each method has one clear purpose
    - Open/Closed: New filesystems can be added without modifying existing code
    - Liskov Substitution: All implementations are interchangeable
    - Interface Segregation: Methods are focused and minimal
    - Dependency Inversion: Code depends on this abstraction, not concrete implementations
    """

    async def exists(self, path: str) -> bool:
        """
        Check if path exists.

        Args:
            path: Relative or absolute path to check

        Returns:
            True if path exists, False otherwise
        """
        ...

    async def is_file(self, path: str) -> bool:
        """
        Check if path is a file.

        Args:
            path: Path to check

        Returns:
            True if path is a file, False otherwise
        """
        ...

    async def is_directory(self, path: str) -> bool:
        """
        Check if path is a directory.

        Args:
            path: Path to check

        Returns:
            True if path is a directory, False otherwise
        """
        ...

    async def list_directory(self, path: str, pattern: str | None = None) -> list[str]:
        """
        List directory contents with optional glob pattern.

        Args:
            path: Directory path to list
            pattern: Optional glob pattern (e.g., "*.txt")

        Returns:
            List of filenames in the directory

        Raises:
            FileNotFoundError: If directory doesn't exist
            NotADirectoryError: If path is not a directory
        """
        ...

    async def read_bytes(self, path: str) -> bytes:
        """
        Read file as bytes.

        Args:
            path: Path to file

        Returns:
            File contents as bytes

        Raises:
            FileNotFoundError: If file doesn't exist
            PermissionError: If access is denied
        """
        ...

    async def read_text(self, path: str, encoding: str = "utf-8") -> str:
        """
        Read file as text.

        Args:
            path: Path to file
            encoding: Text encoding (default: utf-8)

        Returns:
            File contents as string

        Raises:
            FileNotFoundError: If file doesn't exist
            PermissionError: If access is denied
            UnicodeDecodeError: If file cannot be decoded
        """
        ...

    async def write_bytes(self, path: str, data: bytes) -> int:
        """
        Write bytes to file.

        Args:
            path: Path to file
            data: Bytes to write

        Returns:
            Number of bytes written

        Raises:
            PermissionError: If write access is denied
            OSError: If write fails
        """
        ...

    async def write_text(self, path: str, content: str, encoding: str = "utf-8") -> int:
        """
        Write text to file.

        Args:
            path: Path to file
            content: Text content to write
            encoding: Text encoding (default: utf-8)

        Returns:
            Number of bytes written

        Raises:
            PermissionError: If write access is denied
            OSError: If write fails
        """
        ...

    async def copy(self, source: str, destination: str) -> None:
        """
        Copy file from source to destination.

        Args:
            source: Source file path
            destination: Destination file path

        Raises:
            FileNotFoundError: If source doesn't exist
            PermissionError: If access is denied
            OSError: If copy fails
        """
        ...

    async def move(self, source: str, destination: str) -> None:
        """
        Move file from source to destination.

        Args:
            source: Source file path
            destination: Destination file path

        Raises:
            FileNotFoundError: If source doesn't exist
            PermissionError: If access is denied
            OSError: If move fails
        """
        ...

    async def delete(self, path: str) -> None:
        """
        Delete file or empty directory.

        Args:
            path: Path to delete

        Raises:
            FileNotFoundError: If path doesn't exist
            PermissionError: If access is denied
            OSError: If directory is not empty
        """
        ...

    async def delete_tree(self, path: str) -> None:
        """
        Recursively delete directory tree.

        Args:
            path: Root directory to delete

        Raises:
            FileNotFoundError: If path doesn't exist
            PermissionError: If access is denied
        """
        ...

    async def create_directory(self, path: str, parents: bool = True) -> None:
        """
        Create directory, optionally creating parents.

        Args:
            path: Directory path to create
            parents: If True, create parent directories as needed

        Raises:
            FileExistsError: If directory already exists and parents=False
            PermissionError: If access is denied
        """
        ...

    async def get_size(self, path: str) -> int:
        """
        Get file size in bytes.

        Args:
            path: Path to file

        Returns:
            File size in bytes

        Raises:
            FileNotFoundError: If file doesn't exist
        """
        ...

    async def get_modified_time(self, path: str) -> float:
        """
        Get modification time as timestamp.

        Args:
            path: Path to file

        Returns:
            Modification time as Unix timestamp

        Raises:
            FileNotFoundError: If file doesn't exist
        """
        ...

    def join_paths(self, *parts: str) -> str:
        """
        Join path components.

        Args:
            *parts: Path components to join

        Returns:
            Joined path string
        """
        ...

    def get_absolute_path(self, path: str) -> str:
        """
        Convert relative path to absolute path.

        Args:
            path: Relative or absolute path

        Returns:
            Absolute path
        """
        ...
