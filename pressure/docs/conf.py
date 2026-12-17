"""Sphinx configuration for the pressure and mass-flow extension."""

from importlib.metadata import version as distribution_version

project = "Stoner Measurement pressure and mass-flow control"
release = distribution_version("stoner-measurement-pressure")
extensions = ["sphinx.ext.autodoc", "sphinx.ext.napoleon"]
exclude_patterns = ["_build"]
napoleon_custom_sections = [("Keyword Parameters", "params_style")]
