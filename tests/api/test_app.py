"""
Tests for FastAPI application.
"""

from fastapi.testclient import TestClient

from document_splitting_service.api.app import app


class TestHealthEndpoint:
    """Tests for /health endpoint."""

    def test_health_check_success(self):
        """Test health check returns healthy status."""
        with TestClient(app) as client:
            response = client.get("/health")

            assert response.status_code == 200
            data = response.json()

            assert data["status"] == "healthy"
            assert "version" in data
            assert "providers" in data
            assert "filesystem" in data

    def test_health_check_includes_providers(self):
        """Test health check includes provider status."""
        with TestClient(app) as client:
            response = client.get("/health")

            assert response.status_code == 200
            data = response.json()

            providers = data["providers"]
            assert "mistral" in providers
            assert "openai" in providers
            assert "ollama" in providers
            assert "lmstudio" in providers


class TestRootEndpoint:
    """Tests for / endpoint."""

    def test_root_returns_service_info(self):
        """Test root endpoint returns service information."""
        with TestClient(app) as client:
            response = client.get("/")

            assert response.status_code == 200
            data = response.json()

            assert "service" in data
            assert "version" in data
            assert "docs" in data
            assert "health" in data


class TestSplitEndpoint:
    """Tests for /api/v1/split endpoint."""

    def test_split_requires_batch_id(self):
        """Test split endpoint requires batch_id."""
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/split",
                json={"input_path": "/test"},  # Missing batch_id
            )

            assert response.status_code == 422  # Validation error

    def test_split_requires_input_path(self):
        """Test split endpoint requires input_path."""
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/split",
                json={"batch_id": "test"},  # Missing input_path
            )

            assert response.status_code == 422  # Validation error

    def test_split_validates_request_model(self):
        """Test split endpoint validates request model."""
        with TestClient(app) as client:
            # Valid request structure
            response = client.post(
                "/api/v1/split",
                json={
                    "batch_id": "BK0005",
                    "input_path": "test/path",
                    "pattern": "*.tif",
                },
            )

            # Will fail due to missing files, but request structure is valid
            # So we should not get validation error (422)
            assert response.status_code != 422


class TestAPIDocumentation:
    """Tests for API documentation."""

    def test_openapi_schema_available(self):
        """Test OpenAPI schema is available."""
        with TestClient(app) as client:
            response = client.get("/openapi.json")

            assert response.status_code == 200
            data = response.json()

            assert "openapi" in data
            assert "info" in data
            assert "paths" in data

    def test_docs_available(self):
        """Test Swagger UI docs are available."""
        with TestClient(app) as client:
            response = client.get("/docs")

            assert response.status_code == 200

    def test_redoc_available(self):
        """Test ReDoc documentation is available."""
        with TestClient(app) as client:
            response = client.get("/redoc")

            assert response.status_code == 200
