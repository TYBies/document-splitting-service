"""
Configuration Validation Tests - Fix 5
These tests verify that configuration is properly validated with guards.
Initially, these tests will FAIL until validation is strengthened.
"""

import pytest
import os
from pathlib import Path
from unittest.mock import patch
import sys

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


class TestConfigurationValidation:
    """Test suite for configuration validation guards."""

    def test_config_validates_llm_credentials(self):
        """Test that LLM provider credentials are validated."""
        from document_splitting_service.config import SplittingConfig
        from pydantic import ValidationError

        # Test Mistral provider without API key - should FAIL initially
        with patch.dict(os.environ, {"LLM_PROVIDER": "mistral", "MISTRAL_API_KEY": ""}, clear=True):
            with pytest.raises(ValidationError) as exc_info:
                config = SplittingConfig()
            assert (
                "mistral_api_key" in str(exc_info.value).lower()
                or "required" in str(exc_info.value).lower()
            )

        # Test OpenAI provider without API key - should FAIL initially
        with patch.dict(os.environ, {"LLM_PROVIDER": "openai", "OPENAI_API_KEY": ""}, clear=True):
            with pytest.raises(ValidationError) as exc_info:
                config = SplittingConfig()
            assert (
                "openai_api_key" in str(exc_info.value).lower()
                or "required" in str(exc_info.value).lower()
            )

    def test_config_validates_threshold_ranges(self):
        """Test that threshold values are validated to be in 0.0-1.0 range."""
        from document_splitting_service.config import SplittingConfig
        from pydantic import ValidationError

        # Test confidence thresholds outside valid range - should FAIL initially
        invalid_thresholds = [
            {"CONFIDENCE_THRESHOLD": "-0.1"},
            {"CONFIDENCE_THRESHOLD": "1.5"},
            {"CONFIDENCE_THRESHOLD": "2.0"},
            {"MIN_CONFIDENCE_THRESHOLD": "-0.5"},
            {"MIN_CONFIDENCE_THRESHOLD": "1.1"},
        ]

        for env_vars in invalid_thresholds:
            with patch.dict(os.environ, env_vars, clear=False):
                with pytest.raises(ValidationError) as exc_info:
                    config = SplittingConfig()
                assert (
                    "must be between 0.0 and 1.0" in str(exc_info.value)
                    or "range" in str(exc_info.value).lower()
                )

    def test_config_validates_file_paths(self):
        """Test that file system paths are validated."""
        from document_splitting_service.config import SplittingConfig
        from pydantic import ValidationError

        # Test invalid paths - should FAIL initially if not validated
        invalid_paths = [
            {"LOCAL_STORAGE_PATH": "/nonexistent/path/that/does/not/exist"},
            {"LOCAL_STORAGE_PATH": "relative/path/without/absolute"},
        ]

        for env_vars in invalid_paths:
            with patch.dict(os.environ, {**env_vars, "STORAGE_BACKEND": "local"}, clear=False):
                # Should either raise ValidationError or create the directory
                try:
                    config = SplittingConfig()
                    # If no error, check if path was created or validated
                    if "nonexistent" in env_vars.get("LOCAL_STORAGE_PATH", ""):
                        pytest.fail("Config should validate path existence or create it")
                except ValidationError:
                    pass  # Expected for invalid paths

    def test_config_validates_provider_compatibility(self):
        """Test that multi-provider configurations are compatible."""
        from document_splitting_service.config import SplittingConfig
        from pydantic import ValidationError

        # Test incompatible provider combinations - should FAIL initially
        with patch.dict(
            os.environ,
            {
                "LLM_PROVIDER": "ollama",
                "CLASSIFICATION_PROVIDER": "mistral",
                "MISTRAL_API_KEY": "",  # Missing required key for classification
            },
            clear=False,
        ):
            with pytest.raises(ValidationError) as exc_info:
                config = SplittingConfig()
            assert (
                "mistral" in str(exc_info.value).lower() or "api_key" in str(exc_info.value).lower()
            )

    def test_config_validates_webdav_settings(self):
        """Test WebDAV configuration validation when storage backend is webdav."""
        from document_splitting_service.config import SplittingConfig
        from pydantic import ValidationError

        # Test WebDAV without required settings - should FAIL initially
        with patch.dict(
            os.environ,
            {
                "STORAGE_BACKEND": "webdav",
                "WEBDAV_URL": "",
                "WEBDAV_USERNAME": "",
                "WEBDAV_PASSWORD": "",
            },
            clear=False,
        ):
            with pytest.raises(ValidationError) as exc_info:
                config = SplittingConfig()
            assert "webdav" in str(exc_info.value).lower()

    def test_config_validates_model_names(self):
        """Test that model names are validated against known models."""
        from document_splitting_service.config import SplittingConfig
        from pydantic import ValidationError

        # Test invalid model names - should FAIL initially
        invalid_models = [
            {"MISTRAL_MODEL": "invalid-model-name"},
            {"CLASSIFICATION_MODEL": "non-existent-model"},
            {"EXTRACTION_MODEL": "fake-model-v1"},
        ]

        for env_vars in invalid_models:
            with patch.dict(os.environ, env_vars, clear=False):
                # Should validate model names
                try:
                    config = SplittingConfig()
                    # Check if model validation is implemented
                    model_name = list(env_vars.values())[0]
                    if "invalid" in model_name or "fake" in model_name:
                        pytest.fail(f"Config should validate model name: {model_name}")
                except ValidationError:
                    pass  # Expected for invalid models

    def test_config_has_startup_validation(self):
        """Test that configuration validation happens at startup."""
        # Check if main app file includes config validation
        app_file = Path(__file__).parent.parent / "src/document_splitting_service/api/app.py"

        if app_file.exists():
            with open(app_file) as f:
                content = f.read()

                # This will FAIL if startup validation is not implemented
                assert "SplittingConfig" in content, "App must import SplittingConfig"
                assert (
                    "validate" in content.lower() or "ValidationError" in content
                ), "App must validate configuration at startup"

    def test_config_validates_batch_settings(self):
        """Test batch processing configuration validation."""
        from document_splitting_service.config import SplittingConfig
        from pydantic import ValidationError

        # Test invalid batch settings - should FAIL initially
        invalid_batch_settings = [
            {"MAX_BATCH_SIZE": "0"},  # Should be positive
            {"MAX_BATCH_SIZE": "-10"},  # Should be positive
            {"BATCH_TIMEOUT": "-1"},  # Should be positive
            {"MAX_WORKERS": "0"},  # Should be at least 1
        ]

        for env_vars in invalid_batch_settings:
            with patch.dict(os.environ, env_vars, clear=False):
                with pytest.raises(ValidationError) as exc_info:
                    config = SplittingConfig()
                assert (
                    "greater than" in str(exc_info.value).lower()
                    or "positive" in str(exc_info.value).lower()
                )

    def test_config_environment_documentation(self):
        """Test that all config fields are documented in .env.example."""
        from document_splitting_service.config import SplittingConfig

        env_example = Path(__file__).parent.parent / ".env.example"
        if not env_example.exists():
            pytest.fail(".env.example file must exist for configuration documentation")

        with open(env_example) as f:
            env_content = f.read()

        # Get all config fields
        config_fields = SplittingConfig.model_fields.keys()

        # Check each field is documented - will FAIL for undocumented fields
        missing_docs = []
        for field in config_fields:
            env_var = field.upper()
            if env_var not in env_content:
                missing_docs.append(env_var)

        assert (
            not missing_docs
        ), f"Config fields not documented in .env.example: {', '.join(missing_docs)}"

    def test_config_fails_fast_with_clear_errors(self):
        """Test that config validation provides clear, actionable error messages."""
        from document_splitting_service.config import SplittingConfig
        from pydantic import ValidationError

        # Test various invalid configs - errors should be clear
        with patch.dict(os.environ, {"CONFIDENCE_THRESHOLD": "invalid"}, clear=False):
            try:
                config = SplittingConfig()
                pytest.fail("Should raise ValidationError for invalid threshold")
            except ValidationError as e:
                error_message = str(e)
                # This will FAIL if error messages are not clear
                assert (
                    "CONFIDENCE_THRESHOLD" in error_message or "confidence" in error_message.lower()
                )
                assert (
                    "float" in error_message.lower()
                    or "number" in error_message.lower()
                    or "0.0 and 1.0" in error_message
                )

    def test_config_circuit_breaker_validation(self):
        """Test circuit breaker configuration validation."""
        from document_splitting_service.config import SplittingConfig
        from pydantic import ValidationError

        # Test invalid circuit breaker settings - should FAIL initially
        invalid_circuit_settings = [
            {"CIRCUIT_FAILURE_THRESHOLD": "0"},  # Should be positive
            {"CIRCUIT_FAILURE_THRESHOLD": "-5"},  # Should be positive
            {"CIRCUIT_RECOVERY_TIMEOUT": "-10"},  # Should be positive
        ]

        for env_vars in invalid_circuit_settings:
            with patch.dict(os.environ, env_vars, clear=False):
                with pytest.raises(ValidationError) as exc_info:
                    config = SplittingConfig()
                assert (
                    "positive" in str(exc_info.value).lower()
                    or "greater than 0" in str(exc_info.value).lower()
                )
