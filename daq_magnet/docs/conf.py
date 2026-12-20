"""Sphinx configuration for the DAQ magnet extension."""

import sys
import tomllib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))

project = "Stoner Measurement DAQ magnet control"
extensions = ["sphinx.ext.autodoc", "sphinx.ext.napoleon"]
with (root / "pyproject.toml").open("rb") as manifest:
    release = tomllib.load(manifest)["project"]["version"]
exclude_patterns = ["_build", "daq_magnet.rst"]
napoleon_custom_sections = [("Keyword Parameters", "params_style")]
