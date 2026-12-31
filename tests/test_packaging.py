import ast
import re
from pathlib import Path

import lutaml
import lutaml_rs

ROOT = Path(__file__).resolve().parent.parent
PYTHON = ROOT / "python"


def _toml_value(text: str, key: str) -> str:
    match = re.search(rf'^{re.escape(key)}\s*=\s*"([^"]+)"', text, re.M)
    assert match, key
    return match.group(1)


def test_pyproject_metadata_declares_typing_and_packages():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert _toml_value(text, "name").strip() == "lutaml"
    assert _toml_value(text, "requires-python").strip() == ">=3.9"
    assert 'python-packages = ["lutaml", "lutaml_rs"]' in text
    assert 'module-name = "lutaml._lutaml_native"' in text
    assert '"Typing :: Typed"' in text
    for version in ("3.9", "3.10", "3.11", "3.12", "3.13"):
        assert f'"Programming Language :: Python :: {version}"' in text
    assert "test = [\"pytest\", \"pyyaml\"]" in text


def test_version_matches_cargo_and_pyproject():
    cargo = (ROOT / "Cargo.toml").read_text(encoding="utf-8")
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    cargo_version = _toml_value(cargo, "version")
    project_version = _toml_value(pyproject, "version")
    assert lutaml.__version__ == cargo_version
    assert lutaml_rs.__version__ == cargo_version
    assert project_version == cargo_version


def test_py_typed_markers_ship_in_both_packages():
    for package in ("lutaml", "lutaml_rs"):
        marker = PYTHON / package / "py.typed"
        assert marker.is_file()
        assert (PYTHON / package / "__init__.pyi").is_file()


def test_stubs_parse_and_cover_every_public_name():
    for package in ("lutaml", "lutaml_rs"):
        stub = PYTHON / package / "__init__.pyi"
        tree = ast.parse(stub.read_text(encoding="utf-8"))
        assert tree is not None
    native_stub = PYTHON / "lutaml" / "_lutaml_native.pyi"
    assert ast.parse(native_stub.read_text(encoding="utf-8")) is not None

    lutaml_stub = (PYTHON / "lutaml" / "__init__.pyi").read_text(encoding="utf-8")
    reexport_stub = (PYTHON / "lutaml_rs" / "__init__.pyi").read_text(encoding="utf-8")
    for name in lutaml.__all__:
        assert hasattr(lutaml, name), name
        assert hasattr(lutaml_rs, name), name
        assert re.search(rf"\b{re.escape(name)}\b", lutaml_stub), name
        assert re.search(rf"\b{re.escape(name)}\b", reexport_stub), name


def test_public_all_is_sorted_and_unique():
    names = lutaml.__all__
    assert len(names) == len(set(names))
    assert names == sorted(names)
    assert list(lutaml_rs.__all__) == names


def test_smoke_import_and_capabilities_are_strings():
    assert isinstance(lutaml.capabilities(), list)
    assert all(isinstance(token, str) and token for token in lutaml.capabilities())
    assert lutaml.validate_bundle()["checksum"].startswith("sha256:")


def test_examples_compile_without_running():
    examples = sorted((ROOT / "examples").glob("*.py"))
    assert examples
    for path in examples:
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
