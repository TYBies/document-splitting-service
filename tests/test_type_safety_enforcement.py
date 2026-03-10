"""
Type Safety Enforcement Tests - Fix 2
These tests verify that strict type checking is enabled and all code is properly typed.
Initially, these tests will FAIL until type hints are added and mypy is configured strictly.
"""

import subprocess
import ast
from pathlib import Path
import pytest
from typing import List, Set


class TestTypeSafetyEnforcement:
    """Test suite to enforce strict type safety with mypy."""

    def test_mypy_strict_mode_enabled(self):
        """Test that mypy is configured with strict mode in pyproject.toml."""
        pyproject_path = Path(__file__).parent.parent / "pyproject.toml"

        with open(pyproject_path) as f:
            content = f.read()

            # Check for strict mode settings - these will FAIL initially
            strict_settings = [
                "disallow_untyped_defs = true",
                "disallow_any_unimported = true",
                "no_implicit_optional = true",
                "warn_redundant_casts = true",
                "warn_unused_ignores = true",
                "warn_no_return = true",
                "check_untyped_defs = true",
                "strict_optional = true",
                "warn_return_any = true",
            ]

            missing_settings = []
            for setting in strict_settings:
                if setting not in content:
                    missing_settings.append(setting)

            assert not missing_settings, (
                f"mypy strict settings missing in pyproject.toml: " f"{', '.join(missing_settings)}"
            )

    def test_no_mypy_errors(self):
        """Test that running mypy produces no errors."""
        # Run mypy on the source code
        result = subprocess.run(
            ["poetry", "run", "mypy", "src"],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )

        # This will FAIL initially due to type errors
        assert result.returncode == 0, f"mypy found type errors:\n{result.stdout}\n{result.stderr}"

    def test_all_functions_have_type_hints(self):
        """Test that all functions have complete type hints."""

        def check_function_annotations(tree, filepath) -> List[str]:
            """Check if all functions in AST have type annotations."""
            missing_annotations = []

            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    # Skip special methods and test functions
                    if node.name.startswith("__") and node.name.endswith("__"):
                        continue
                    if filepath.parent.name == "tests":
                        continue

                    # Check return type annotation
                    if node.returns is None and node.name != "__init__":
                        missing_annotations.append(
                            f"{filepath.name}:{node.lineno} - {node.name} missing return type"
                        )

                    # Check parameter annotations
                    for arg in node.args.args:
                        if arg.arg != "self" and arg.annotation is None:
                            missing_annotations.append(
                                f"{filepath.name}:{node.lineno} - {node.name}({arg.arg}) missing type"
                            )

            return missing_annotations

        src_path = Path(__file__).parent.parent / "src"
        all_missing = []

        for py_file in src_path.rglob("*.py"):
            if "__pycache__" not in str(py_file):
                with open(py_file) as f:
                    try:
                        tree = ast.parse(f.read())
                        missing = check_function_annotations(tree, py_file)
                        all_missing.extend(missing)
                    except SyntaxError:
                        pass  # Skip files with syntax errors

        # This will FAIL for functions without type hints
        assert not all_missing, (
            f"Functions missing type annotations:\n"
            + "\n".join(all_missing[:10])
            + (f"\n... and {len(all_missing)-10} more" if len(all_missing) > 10 else "")
        )

    def test_critical_modules_fully_typed(self):
        """Test that critical modules have 100% type coverage."""
        critical_modules = [
            "src/document_splitting_service/config.py",
            "src/document_splitting_service/agents/boundary_detection.py",
            "src/document_splitting_service/agents/register_detection.py",
            "src/document_splitting_service/agents/document_assembly.py",
            "src/document_splitting_service/api/app.py",
        ]

        for module in critical_modules:
            module_path = Path(__file__).parent.parent / module

            if module_path.exists():
                # Run mypy on specific module with strict settings
                result = subprocess.run(
                    [
                        "poetry",
                        "run",
                        "mypy",
                        "--disallow-untyped-defs",
                        "--disallow-any-unimported",
                        "--no-implicit-optional",
                        str(module_path),
                    ],
                    capture_output=True,
                    text=True,
                    cwd=Path(__file__).parent.parent,
                )

                # This will FAIL for modules with incomplete typing
                assert (
                    result.returncode == 0
                ), f"Critical module {module} has type errors:\n{result.stdout}"

    def test_no_any_types_in_critical_code(self):
        """Test that critical code doesn't use 'Any' type."""
        critical_paths = [
            Path(__file__).parent.parent / "src/document_splitting_service/agents",
            Path(__file__).parent.parent / "src/document_splitting_service/strategies",
        ]

        files_with_any: Set[str] = set()

        for path in critical_paths:
            if path.exists():
                for py_file in path.rglob("*.py"):
                    with open(py_file) as f:
                        content = f.read()
                        # Simple check for Any import/usage
                        if "from typing import" in content and "Any" in content:
                            # More sophisticated check for actual usage
                            if ": Any" in content or "[Any" in content or "Any]" in content:
                                files_with_any.add(
                                    str(py_file.relative_to(Path(__file__).parent.parent))
                                )

        # This will FAIL if Any type is used
        assert not files_with_any, (
            f"Critical files using 'Any' type (should use specific types): "
            f"{', '.join(sorted(files_with_any))}"
        )

    def test_ci_runs_type_checking(self):
        """Test that CI/CD pipeline runs mypy type checking."""
        ci_file = Path(__file__).parent.parent / ".github/workflows/ci.yml"

        if ci_file.exists():
            with open(ci_file) as f:
                content = f.read()

                # This will FAIL if CI doesn't run mypy
                assert "mypy" in content, "CI pipeline must include mypy type checking step"
                # Check for strict mode
                assert (
                    "--strict" in content or "disallow-untyped" in content
                ), "CI pipeline must run mypy with strict settings"
