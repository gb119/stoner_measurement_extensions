"""Sphinx configuration for the DAQ magnet extension."""

from importlib.metadata import version as distribution_version

project = "Stoner Measurement DAQ magnet control"
release = distribution_version("stoner-measurement-daq-magnet")
exclude_patterns = ["_build"]
