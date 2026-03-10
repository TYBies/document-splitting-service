"""
Test Coverage Enforcement Tests - Fix 1
These tests verify that we achieve and maintain >80% test coverage.
Initially, these tests will FAIL until coverage improvements are implemented.
"""

import subprocess
import json
import pytest
from pathlib import Path


class TestCoverageEnforcement:
    """Test suite to enforce minimum code coverage requirements."""

    def test_overall_coverage_above_80_percent(self):
        """Test that overall code coverage is above 80%."""
        # Run coverage and capture output
        result = subprocess.run(
            ["poetry", "run", "pytest", "--cov=src", "--cov-report=json", "--quiet"],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )

        # Parse coverage report
        coverage_file = Path(__file__).parent.parent / "coverage.json"
        if coverage_file.exists():
            with open(coverage_file) as f:
                coverage_data = json.load(f)
                total_coverage = coverage_data["totals"]["percent_covered"]

                # This will FAIL initially - we expect coverage to be below 80%
                assert total_coverage >= 80.0, (
                    f"Coverage {total_coverage:.1f}% is below required 80%. "
                    f"Need to add tests for uncovered code."
                )
        else:
            pytest.fail("Coverage report not generated. Run: pytest --cov=src --cov-report=json")

    def test_critical_agents_have_coverage(self):
        """Test that all critical agents have adequate test coverage."""
        critical_modules = [
            "src.document_splitting_service.agents.boundary_detection",
            "src.document_splitting_service.agents.register_detection",
            "src.document_splitting_service.agents.document_assembly",
        ]

        result = subprocess.run(
            ["poetry", "run", "pytest", "--cov=src", "--cov-report=json", "--quiet"],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )

        coverage_file = Path(__file__).parent.parent / "coverage.json"
        if coverage_file.exists():
            with open(coverage_file) as f:
                coverage_data = json.load(f)
                files = coverage_data.get("files", {})

                for module in critical_modules:
                    module_path = module.replace(".", "/") + ".py"

                    # Find the module in coverage data
                    module_coverage = None
                    for file_path, file_data in files.items():
                        if module_path in file_path:
                            module_coverage = file_data["summary"]["percent_covered"]
                            break

                    # This will FAIL initially for modules with low coverage
                    assert module_coverage is not None and module_coverage >= 80.0, (
                        f"Critical module {module} has {module_coverage:.1f}% coverage, "
                        f"below required 80%"
                    )

    def test_coverage_config_enforces_minimum(self):
        """Test that pyproject.toml enforces minimum coverage."""
        pyproject_path = Path(__file__).parent.parent / "pyproject.toml"

        with open(pyproject_path) as f:
            content = f.read()

            # This will FAIL initially - config doesn't enforce minimum
            assert (
                "fail_under" in content
            ), "pyproject.toml must include [tool.coverage.report] fail_under setting"

            # Check that fail_under is set to at least 80
            if "fail_under" in content:
                # Simple check - in production would use toml parser
                assert (
                    "fail_under = 80" in content or "fail_under = 8" in content
                ), "Coverage fail_under must be set to at least 80"

    def test_ci_pipeline_enforces_coverage(self):
        """Test that CI/CD pipeline enforces coverage requirements."""
        ci_file = Path(__file__).parent.parent / ".github/workflows/ci.yml"

        if ci_file.exists():
            with open(ci_file) as f:
                content = f.read()

                # This will FAIL initially if CI doesn't enforce coverage
                assert (
                    "--cov-fail-under=80" in content or "fail_under" in content
                ), "CI pipeline must enforce minimum 80% coverage"
        else:
            pytest.fail("CI pipeline configuration not found at .github/workflows/ci.yml")

    def test_new_code_has_tests(self):
        """Test that new code additions have corresponding tests."""
        # This is a placeholder for checking that new files have test files
        src_path = Path(__file__).parent.parent / "src"
        test_path = Path(__file__).parent

        # Get all Python files in src (excluding __pycache__)
        src_files = list(src_path.rglob("*.py"))
        src_files = [f for f in src_files if "__pycache__" not in str(f)]

        # For each src file, check if corresponding test exists
        missing_tests = []
        for src_file in src_files:
            if "__init__.py" not in src_file.name:
                # Construct expected test file name
                relative_path = src_file.relative_to(src_path)
                test_file_name = f"test_{relative_path.stem}.py"

                # Check if test file exists somewhere in tests directory
                test_files = list(test_path.rglob(test_file_name))
                if not test_files:
                    missing_tests.append(str(relative_path))

        # This will FAIL for files without tests
        assert not missing_tests, (
            f"The following source files lack corresponding test files: "
            f"{', '.join(missing_tests[:5])}{'...' if len(missing_tests) > 5 else ''}"
        )
