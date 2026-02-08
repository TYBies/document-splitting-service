"""
Filesystem Factory for document-splitting-service.

Creates filesystem instances based on configuration,
following the Factory pattern for SOLID compliance.
"""

from typing import Any

from document_splitting_service.config import SplittingConfig
from document_splitting_service.filesystem.local import LocalFilesystem
from document_splitting_service.filesystem.protocols import FilesystemStrategy
from document_splitting_service.filesystem.webdav import WebDAVFilesystem


class FilesystemFactory:
    """
    Factory for creating filesystem instances.

    This factory creates the appropriate filesystem implementation
    based on configuration, allowing runtime switching between
    different storage backends without code changes.

    Follows the Factory pattern to ensure:
    - Open/Closed Principle: New filesystems can be added without modifying existing code
    - Dependency Inversion: Code depends on FilesystemStrategy, not concrete implementations
    """

    def __init__(self) -> None:
        """Initialize FilesystemFactory."""
        self._registry: dict[str, type] = {
            "local": LocalFilesystem,
            "webdav": WebDAVFilesystem,
            # Future: "smb": SMBFilesystem,
            # Future: "s3": S3Filesystem,
        }

    def register(self, name: str, filesystem_class: type) -> None:
        """
        Register a new filesystem type.

        Args:
            name: Filesystem type name
            filesystem_class: Filesystem implementation class
        """
        self._registry[name] = filesystem_class

    def create(self, filesystem_type: str, **kwargs: Any) -> FilesystemStrategy:
        """
        Create filesystem instance.

        Args:
            filesystem_type: Type of filesystem ("local", "webdav", etc.)
            **kwargs: Filesystem-specific configuration

        Returns:
            Filesystem instance implementing FilesystemStrategy

        Raises:
            ValueError: If filesystem type is unknown
        """
        if filesystem_type not in self._registry:
            available = ", ".join(self._registry.keys())
            raise ValueError(
                f"Unknown filesystem type: {filesystem_type}. " f"Available types: {available}"
            )

        filesystem_class = self._registry[filesystem_type]
        instance: FilesystemStrategy = filesystem_class(**kwargs)
        return instance

    def from_config(
        self, config: SplittingConfig, filesystem_type: str | None = None
    ) -> FilesystemStrategy:
        """
        Create filesystem from SplittingConfig.

        Args:
            config: SplittingConfig configuration object
            filesystem_type: Optional override for filesystem type (defaults to config.filesystem_type)

        Returns:
            Configured filesystem instance

        Raises:
            ValueError: If configuration is invalid

        Example:
            # Use type from config
            fs = factory.from_config(config)

            # Override type dynamically (for UI selection)
            fs = factory.from_config(config, filesystem_type="webdav")
        """
        # Use override if provided, otherwise use config
        fs_type = filesystem_type if filesystem_type is not None else config.filesystem_type

        if fs_type == "local":
            return self.create("local", base_path=config.local_input_dir)

        elif fs_type == "webdav":
            if not config.webdav_url:
                raise ValueError("WebDAV URL is required for webdav filesystem")
            if not config.webdav_username:
                raise ValueError("WebDAV username is required for webdav filesystem")
            if not config.webdav_password:
                raise ValueError("WebDAV password is required for webdav filesystem")

            return self.create(
                "webdav",
                base_url=config.webdav_url,
                username=config.webdav_username,
                password=(
                    config.webdav_password.get_secret_value()
                    if hasattr(config.webdav_password, "get_secret_value")
                    else config.webdav_password
                ),
                webdav_path=config.webdav_path,
                verify_ssl=config.webdav_verify_ssl,
            )

        else:
            raise ValueError(f"Unknown filesystem type: {fs_type}")


# Singleton instance for global use
_factory = FilesystemFactory()


def create_filesystem(config: SplittingConfig) -> FilesystemStrategy:
    """
    Convenience function to create filesystem from config.

    Args:
        config: SplittingConfig instance

    Returns:
        Configured filesystem instance
    """
    return _factory.from_config(config)
