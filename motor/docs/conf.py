"""Sphinx configuration for the motor extension's documentation."""

from importlib.metadata import version as distribution_version

project = "Stoner Measurement motor control"
release = distribution_version("stoner-measurement-motor")
extensions = ["sphinx.ext.autodoc", "sphinx.ext.napoleon"]
exclude_patterns = ["_build"]
napoleon_custom_sections = [("Keyword Parameters", "params_style")]
