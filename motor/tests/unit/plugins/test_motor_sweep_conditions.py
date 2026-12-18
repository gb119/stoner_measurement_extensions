"""Runtime feedback tests for the monitor-and-filter sweep generator."""

from __future__ import annotations

import pytest
from stoner_measurement.core.validation import ValidationError
from stoner_measurement_motor.plugins.sweep import MotorControllerSweepPlugin


@pytest.mark.parametrize(
    "sweep_class",
    [MotorControllerSweepPlugin],
)
def test_configure_rejects_matching_conditions_without_accessing_hardware(qapp, sweep_class):
    sweep = sweep_class()
    sweep.sweep_generator.start_condition = "temp.stable_1 == 0"
    sweep.sweep_generator.termination_condition = "temp.stable_1 == 0"

    with pytest.raises(ValidationError, match="start and termination conditions must be different"):
        sweep.configure()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
