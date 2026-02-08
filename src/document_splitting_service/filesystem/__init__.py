"""
Filesystem abstraction layer for document-splitting-service.

Provides pluggable filesystem backends (local, WebDAV/Nextcloud)
following SOLID principles via Strategy Pattern.
"""

from document_splitting_service.filesystem.factory import (
    FilesystemFactory,
    create_filesystem,
)
from document_splitting_service.filesystem.local import LocalFilesystem
from document_splitting_service.filesystem.protocols import FilesystemStrategy
from document_splitting_service.filesystem.webdav import WebDAVFilesystem

__all__ = [
    "FilesystemFactory",
    "FilesystemStrategy",
    "LocalFilesystem",
    "WebDAVFilesystem",
    "create_filesystem",
]
