"""
Tests for project structure and configuration.
Following TDD approach - these tests are written BEFORE implementation.
"""

import sys
import tomllib
from pathlib import Path

import pytest


class TestProjectStructure:
    """Test that the project structure is correctly set up."""

    def test_project_root_exists(self):
        """Test that the project root directory exists."""
        project_root = Path(__file__).parent.parent
        assert project_root.exists()
        assert project_root.is_dir()

    def test_required_directories_exist(self):
        """Test that all required directories are present."""
        project_root = Path(__file__).parent.parent
        required_dirs = [
            "src",
            "src/document_splitting_service",
            "src/document_splitting_service/models",
            "src/document_splitting_service/agents",
            "src/document_splitting_service/services",
            "src/document_splitting_service/utils",
            "src/document_splitting_service/strategies",
            "tests",
            "examples",
            "docs",
        ]

        for dir_path in required_dirs:
            full_path = project_root / dir_path
            assert full_path.exists(), f"Directory {dir_path} does not exist"
            assert full_path.is_dir(), f"{dir_path} is not a directory"

    def test_pyproject_toml_exists(self):
        """Test that pyproject.toml exists and is valid."""
        project_root = Path(__file__).parent.parent
        pyproject_path = project_root / "pyproject.toml"

        assert pyproject_path.exists(), "pyproject.toml does not exist"

        # Test that it's valid TOML
        with open(pyproject_path, "rb") as f:
            config = tomllib.load(f)

        # Check required sections
        assert "tool" in config
        assert "poetry" in config["tool"]
        assert "name" in config["tool"]["poetry"]
        assert config["tool"]["poetry"]["name"] == "document-splitting-service"

    def test_required_dependencies(self):
        """Test that all required dependencies are specified."""
        project_root = Path(__file__).parent.parent
        pyproject_path = project_root / "pyproject.toml"

        with open(pyproject_path, "rb") as f:
            config = tomllib.load(f)

        dependencies = config["tool"]["poetry"]["dependencies"]

        # Core dependencies that must be present
        required_deps = [
            "python",
            "mistralai",
            "pillow",
            "numpy",
            "opencv-python",
            "pydantic",
            "pydantic-settings",
            "httpx",
            "tenacity",
            "fastapi",
            "uvicorn",
            "python-multipart",
            "zxing-cpp",
        ]

        for dep in required_deps:
            assert dep in dependencies, f"Missing dependency: {dep}"

        # Check Python version
        python_version = dependencies["python"]
        assert "3.11" in python_version or "3.12" in python_version

    def test_dev_dependencies(self):
        """Test that development dependencies are specified."""
        project_root = Path(__file__).parent.parent
        pyproject_path = project_root / "pyproject.toml"

        with open(pyproject_path, "rb") as f:
            config = tomllib.load(f)

        dev_deps = config["tool"]["poetry"]["group"]["dev"]["dependencies"]

        required_dev = ["pytest", "pytest-asyncio", "pytest-cov", "black", "ruff", "mypy"]

        for dep in required_dev:
            assert dep in dev_deps, f"Missing dev dependency: {dep}"


class TestDockerConfiguration:
    """Test Docker configuration for microservice deployment."""

    def test_dockerfile_exists(self):
        """Test that Dockerfile exists."""
        project_root = Path(__file__).parent.parent
        dockerfile = project_root / "Dockerfile"
        assert dockerfile.exists(), "Dockerfile does not exist"

    def test_dockerfile_content(self):
        """Test that Dockerfile has required content."""
        project_root = Path(__file__).parent.parent
        dockerfile = project_root / "Dockerfile"

        with open(dockerfile) as f:
            content = f.read()

        # Check for multi-stage build
        assert "FROM python:3.11-slim" in content

        # Check for system dependencies
        assert "apt-get update" in content
        assert "opencv" in content.lower() or "libglib2.0-0" in content

        # Check for port exposure
        assert "EXPOSE 8000" in content

        # Check for health check
        assert "HEALTHCHECK" in content or "health" in content.lower()

    def test_docker_compose_exists(self):
        """Test that docker-compose.yml exists."""
        project_root = Path(__file__).parent.parent
        compose_file = project_root / "docker-compose.yml"
        assert compose_file.exists(), "docker-compose.yml does not exist"

    def test_docker_ignore_exists(self):
        """Test that .dockerignore exists."""
        project_root = Path(__file__).parent.parent
        dockerignore = project_root / ".dockerignore"
        assert dockerignore.exists(), ".dockerignore does not exist"


class TestEnvironmentConfiguration:
    """Test environment configuration setup."""

    def test_env_example_exists(self):
        """Test that .env.example exists."""
        project_root = Path(__file__).parent.parent
        env_example = project_root / ".env.example"
        assert env_example.exists(), ".env.example does not exist"

    def test_env_example_content(self):
        """Test that .env.example has all required variables."""
        project_root = Path(__file__).parent.parent
        env_example = project_root / ".env.example"

        with open(env_example) as f:
            content = f.read()

        required_vars = [
            "MISTRAL_API_KEY",
            "DOCUMENT_AI_API_KEY",
            "LOG_LEVEL",
            "MAX_WORKERS",
            "API_PORT",
            "CONFIDENCE_THRESHOLD",
        ]

        for var in required_vars:
            assert var in content, f"Missing environment variable: {var}"

    def test_gitignore_exists(self):
        """Test that .gitignore exists and includes .env."""
        project_root = Path(__file__).parent.parent
        gitignore = project_root / ".gitignore"

        assert gitignore.exists(), ".gitignore does not exist"

        with open(gitignore) as f:
            content = f.read()

        # Check that sensitive files are ignored
        assert ".env" in content
        assert "__pycache__" in content
        assert "*.pyc" in content


class TestPackageStructure:
    """Test that the package can be imported and used."""

    def test_package_init_exists(self):
        """Test that __init__.py files exist in all packages."""
        project_root = Path(__file__).parent.parent

        package_dirs = [
            "src/document_splitting_service",
            "src/document_splitting_service/models",
            "src/document_splitting_service/agents",
            "src/document_splitting_service/services",
            "src/document_splitting_service/utils",
            "src/document_splitting_service/strategies",
        ]

        for pkg_dir in package_dirs:
            init_file = project_root / pkg_dir / "__init__.py"
            assert init_file.exists(), f"Missing __init__.py in {pkg_dir}"

    def test_package_can_be_imported(self):
        """Test that the package can be imported."""
        # Add src to path if not already there
        project_root = Path(__file__).parent.parent
        src_path = str(project_root / "src")
        if src_path not in sys.path:
            sys.path.insert(0, src_path)

        # Try to import the package
        try:
            import document_splitting_service
        except ImportError as e:
            pytest.fail(f"Failed to import document_splitting_service: {e}")

    def test_version_defined(self):
        """Test that package version is defined."""
        project_root = Path(__file__).parent.parent
        src_path = str(project_root / "src")
        if src_path not in sys.path:
            sys.path.insert(0, src_path)

        import document_splitting_service

        assert hasattr(document_splitting_service, "__version__")
        assert document_splitting_service.__version__ == "0.1.0"


class TestReadmeDocumentation:
    """Test that README documentation exists."""

    def test_readme_exists(self):
        """Test that README.md exists."""
        project_root = Path(__file__).parent.parent
        readme = project_root / "README.md"
        assert readme.exists(), "README.md does not exist"

    def test_readme_content(self):
        """Test that README has essential sections."""
        project_root = Path(__file__).parent.parent
        readme = project_root / "README.md"

        with open(readme) as f:
            content = f.read().lower()

        # Check for essential sections
        assert "installation" in content
        assert "usage" in content
        assert "api" in content or "library" in content
        assert "docker" in content or "deployment" in content
