"""Sphinx configuration for the X-ray extension's documentation."""

from importlib.metadata import version as distribution_version

project = "Stoner Measurement X-ray diffractometer"
release = distribution_version("stoner-measurement-xray")
extensions = ["sphinx.ext.autodoc", "sphinx.ext.napoleon"]
exclude_patterns = ["_build"]
napoleon_custom_sections = [("Keyword Parameters", "params_style")]
