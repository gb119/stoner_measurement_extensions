"""Shared per-point timeout settings for every built-in state scan."""

from types import SimpleNamespace

import pytest
from stoner_measurement.plugins import state_scan
from stoner_measurement_motor.plugins.scan import MotorControllerScanPlugin

SCAN_CLASSES = [
    getattr(state_scan, name) for name in state_scan.__all__ if name != "StateScanPlugin"
]


@pytest.mark.parametrize(
    "scan_class",
    [MotorControllerScanPlugin],
)
def test_controller_scan_adds_transition_estimate_to_stability_timeout(qapp, monkeypatch, scan_class):
    plugin = scan_class()
    plugin.settle_timeout_minutes = 0.1
    events = []

    def estimate(target, **options):
        events.append((target, options))
        return 5.0

    controller = SimpleNamespace(estimate_transition_seconds=estimate)
    monkeypatch.setattr(plugin, "_engine", lambda: controller)
    monkeypatch.setattr(scan_class, "limits", property(lambda _: (-100.0, 100.0)))
    monkeypatch.setattr(plugin, "set_state", events.append)
    monkeypatch.setattr(plugin, "is_at_target", lambda: False)
    monkeypatch.setattr(plugin, "get_state", lambda: 2.0)
    times = iter((0.0, 0.0, 7.0, 7.0, 12.0))
    monkeypatch.setattr(
        "stoner_measurement.plugins.state_scan.base.time",
        SimpleNamespace(monotonic=lambda: next(times), sleep=lambda _: None),
    )
    errors = []
    plugin.state_error.connect(errors.append)

    plugin.ramp_to(3.0)

    assert plugin.timed_out
    assert errors == ["Timeout after 11.0s waiting for state to reach 3.0"]
    assert events[0] == 3.0
    assert events[1] == (3.0, {"direction": plugin.direction})



if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
