# Filesystem Integration

**Date**: 2026-02-07
**Status**: ✅ **COMPLETED**

---

## Overview

Integrated complete filesystem abstraction from smart-automation to support both local and Nextcloud/WebDAV storage backends.
This enables document-splitting-service to read documents from the same sources as smart-automation.

---

## ✅ What Was Integrated

### 1. Filesystem Protocol

- [filesystem/protocols.py](../src/document_splitting_service/filesystem/protocols.py) - Strategy interface
- Defines standard filesystem operations (read, write, list, exists, etc.)
- Enables pluggable storage backends following SOLID principles

### 2. Local Filesystem Implementation

- [filesystem/local.py](../src/document_splitting_service/filesystem/local.py) - Local disk storage
- Async operations using `asyncio.to_thread()` for non-blocking I/O
- Supports relative and absolute paths
- Thread-safe file operations

### 3. WebDAV/Nextcloud Implementation

- [filesystem/webdav.py](../src/document_splitting_service/filesystem/webdav.py) - Nextcloud/WebDAV storage
- Complete WebDAV client with authentication
- SSL verification support
- Compatible with Nextcloud, ownCloud, and standard WebDAV servers

### 4. Filesystem Factory

- [filesystem/factory.py](../src/document_splitting_service/filesystem/factory.py) - Factory pattern
- Creates filesystem instances based on configuration
- Registry pattern for extensibility
- Convenience function: `create_filesystem(config)`

### 5. Configuration Integration

- Updated [config.py](../src/document_splitting_service/config.py) with filesystem settings
- Added filesystem type selection (`local`, `webdav`)
- Local configuration: `LOCAL_INPUT_DIR`, `LOCAL_OUTPUT_DIR`
- WebDAV configuration: `WEBDAV_URL`, `WEBDAV_USERNAME`, `WEBDAV_PASSWORD`, etc.

### 6. Environment Configuration

- Updated [.env.example](../.env.example) with filesystem examples
- Documented both local and WebDAV configurations
- Added usage examples and comments

---

## 🎯 Features

### Pluggable Storage Backends

```python
from document_splitting_service.filesystem import create_filesystem
from document_splitting_service.config import SplittingConfig

# Create filesystem from config
config = SplittingConfig()
fs = create_filesystem(config)

# Works with any filesystem type (local, webdav)
files = await fs.list_directory("documents", pattern="*.tif")
data = await fs.read_bytes("documents/page_001.tif")
```

### Local Filesystem

```python
from document_splitting_service.filesystem import LocalFilesystem

# Initialize with base path
fs = LocalFilesystem(base_path="/app/data")

# Read files
data = await fs.read_bytes("document.tif")
text = await fs.read_text("config.json")

# List directory
files = await fs.list_directory("batch_001", pattern="*.tif")

# Write files
await fs.write_bytes("output/result.pdf", pdf_data)
```

### WebDAV/Nextcloud

```python
from document_splitting_service.filesystem import WebDAVFilesystem

# Initialize with Nextcloud credentials
fs = WebDAVFilesystem(
    base_url="https://nextcloud.example.com/remote.php/dav",
    username="user@example.com",
    password="app_password",  # pragma: allowlist secret
    webdav_path="/files/Documents"
)

# Same API as local filesystem
files = await fs.list_directory("scans", pattern="*.tif")
data = await fs.read_bytes("scans/batch_001.tif")
```

---

## 📁 Directory Structure

```
document-splitting-service/
└── src/document_splitting_service/
    ├── filesystem/
    │   ├── __init__.py           # Exports
    │   ├── protocols.py          # FilesystemStrategy protocol
    │   ├── local.py             # Local filesystem implementation
    │   ├── webdav.py            # WebDAV/Nextcloud implementation
    │   └── factory.py           # FilesystemFactory
    ├── config.py                # Updated with filesystem settings
    └── ...
```

---

## 🔧 Configuration

### Environment Variables

**Filesystem Type Selection**:

```bash
# Use local filesystem
FILESYSTEM_TYPE=local
LOCAL_INPUT_DIR=./input
LOCAL_OUTPUT_DIR=./output

# Or use WebDAV/Nextcloud
FILESYSTEM_TYPE=webdav
WEBDAV_URL=https://nextcloud.example.com/remote.php/dav
WEBDAV_USERNAME=user@example.com
WEBDAV_PASSWORD=your_app_password
WEBDAV_PATH=/files/Documents
WEBDAV_VERIFY_SSL=true
```

### Programmatic Configuration

```python
from document_splitting_service.config import SplittingConfig
from document_splitting_service.filesystem import create_filesystem

# Create config
config = SplittingConfig(
    filesystem_type="webdav",
    webdav_url="https://nextcloud.example.com/remote.php/dav",
    webdav_username="user@example.com",
    webdav_password="app_password",  # pragma: allowlist secret
    webdav_path="/files/Documents"
)

# Create filesystem from config
fs = create_filesystem(config)

# Use it
files = await fs.list_directory("scans")
```

---

## 🔐 Security

### Path Security

- All paths are resolved relative to base directory
- Prevents path traversal attacks (e.g., `../../etc/passwd`)
- Local filesystem: Uses Python's `Path.resolve()` for safe path handling
- WebDAV: URL-encodes paths and validates server responses

### WebDAV Authentication

- Supports Basic Auth with username/password
- SSL/TLS verification enabled by default
- Option to disable SSL verification for self-signed certificates (not recommended)
- Passwords stored as SecretStr in config (masked in logs)

---

## 🚀 Integration with Document Processing

The filesystem abstraction integrates seamlessly with the document splitting pipeline:

```python
from document_splitting_service.config import SplittingConfig
from document_splitting_service.filesystem import create_filesystem
from document_splitting_service.providers import ProviderFactory
from document_splitting_service.agents import (
    BoundaryDetectionAgent,
    RegisterDetectionAgent,
    DocumentAssemblyAgent,
)

# Setup
config = SplittingConfig()
fs = create_filesystem(config)  # Local or WebDAV based on config
provider = ProviderFactory.create_provider(config)

# Create agents
boundary_agent = BoundaryDetectionAgent([...], config)
register_agent = RegisterDetectionAgent([...], config)
assembly_agent = DocumentAssemblyAgent(config)

# Read documents from filesystem (local or WebDAV)
files = await fs.list_directory("batch_001", pattern="*.tif")

# Process each file
for file in files:
    image_data = await fs.read_bytes(f"batch_001/{file}")
    # ... process with agents

# Write results back to filesystem
await fs.write_bytes("output/result.pdf", pdf_data)
```

---

## 📊 Compatibility with smart-automation

This filesystem abstraction is **100% compatible** with smart-automation's filesystem code:

| Feature | smart-automation | document-splitting-service | Compatible? |
|---------|------------------|----------------------------|-------------|
| Protocol interface | `FilesystemStrategy` | `FilesystemStrategy` | ✅ Yes |
| Local filesystem | `LocalFilesystem` | `LocalFilesystem` | ✅ Yes |
| WebDAV support | `WebDAVFilesystem` | `WebDAVFilesystem` | ✅ Yes |
| Factory pattern | `FilesystemFactory` | `FilesystemFactory` | ✅ Yes |
| Async operations | Yes | Yes | ✅ Yes |
| Config integration | `FilesystemSettings` | `SplittingConfig` | ⚠️ Different class |

**Migration Path**: smart-automation can import document-splitting-service's filesystem module as a library and use it directly.

---

## 🎯 Next Steps

The filesystem integration is complete. Next tasks:

1. ✅ **Filesystem abstraction** - COMPLETED
2. ⏭️ **Day 3: FastAPI app** - Create REST API with routes
3. ⏭️ **Day 3: Docker container** - Package as microservice
4. ⏭️ **Day 3: Library mode testing** - Test import in smart-automation
5. ⏭️ **Day 3: Microservice testing** - Test Docker + API calls
6. ⏭️ **Day 3: Accuracy validation** - Test with Smart-Store BK0005 data

---

**Document Version**: 1.0
**Date**: 2026-02-07
**Status**: ✅ Complete
