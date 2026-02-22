"""
pytest configuration.

The import/ directory cannot be imported directly because 'import' is a
Python reserved keyword. This conftest registers it in sys.modules under
the alias 'import_' so tests can use: from import_.parser import ...
"""
import importlib.util
import sys
from pathlib import Path

_IMPORT_DIR = Path(__file__).parent / "import"

for _module_file in _IMPORT_DIR.glob("*.py"):
    _module_name = f"import_.{_module_file.stem}"
    if _module_name in sys.modules:
        continue
    _spec = importlib.util.spec_from_file_location(_module_name, _module_file)
    _mod = importlib.util.module_from_spec(_spec)
    sys.modules[_module_name] = _mod

# Also register the package itself
_pkg_spec = importlib.util.spec_from_file_location(
    "import_",
    _IMPORT_DIR / "__init__.py",
    submodule_search_locations=[str(_IMPORT_DIR)],
)
_pkg = importlib.util.module_from_spec(_pkg_spec)
sys.modules["import_"] = _pkg

# Execute each submodule in dependency order
for _stem in ("config", "connection", "schema", "parser", "importer", "verify_connection", "run_import"):
    _mod_name = f"import_.{_stem}"
    _spec = importlib.util.spec_from_file_location(
        _mod_name, _IMPORT_DIR / f"{_stem}.py"
    )
    _mod = importlib.util.module_from_spec(_spec)
    sys.modules[_mod_name] = _mod
    _spec.loader.exec_module(_mod)
    setattr(_pkg, _stem, _mod)
