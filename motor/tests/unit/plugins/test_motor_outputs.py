"""Unified declarations, legacy adapters and built-in plugin compatibility."""


import pytest
from stoner_measurement.core.plugin_outputs import (
    resolve_outputs,
)
from stoner_measurement_motor.plugins.monitor import MotorAngleMonitorPlugin


@pytest.mark.parametrize(
    "plugin_class, flag, label, unit",
    [
        (MotorAngleMonitorPlugin, "report_angle", "Angle", "deg"),
    ],
)
def test_controller_monitor_units_match_published_identifiers(
    qapp, plugin_class, flag, label, unit
):
    plugin = plugin_class()
    setattr(plugin, flag, True)
    key = f"{plugin.instance_name}:{label}"
    assert plugin.reported_value_units()[key] == unit
    assert resolve_outputs(plugin).values[key].units == unit


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
