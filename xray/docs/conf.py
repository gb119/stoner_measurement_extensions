"""Sphinx configuration for the X-ray extension's documentation."""

import sys
import tomllib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))

project = "Stoner Measurement X-ray diffractometer"
extensions = ["sphinx.ext.autodoc", "sphinx.ext.napoleon"]
with (root / "pyproject.toml").open("rb") as manifest:
    release = tomllib.load(manifest)["project"]["version"]
exclude_patterns = ["_build", "xray_diffractometer.rst"]
napoleon_custom_sections = [("Keyword Parameters", "params_style")]
