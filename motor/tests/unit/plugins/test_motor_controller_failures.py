"""Controller failures must abort target waits without accepting cached success."""

from types import SimpleNamespace

import pytest
from stoner_measurement_motor.plugins.scan import MotorControllerScanPlugin
from stoner_measurement_motor.plugins.set_position import SetPositionCommand
from stoner_measurement_motor.plugins.sweep import MotorControllerSweepPlugin


@pytest.mark.parametrize("command_class", [SetPositionCommand])
@pytest.mark.parametrize("status", ["error", "disconnected", "stopped"])
@pytest.mark.parametrize("during_wait", [False, True])
def test_commands_abort_failed_snapshot(command_class, status, during_wait, monkeypatch, qapp):
    failed = SimpleNamespace(engine_status=status)
    healthy = SimpleNamespace(engine_status="polling")
    engine = SimpleNamespace(get_engine_state=lambda: failed)
    engine._state_updates = SimpleNamespace(revision=0, wait=lambda *args: True)
    command = command_class()
    monkeypatch.setattr(command, "_ensure_engine", lambda: engine)
    monkeypatch.setattr(command, "_set_target", lambda *args: None)
    monkeypatch.setattr(command, "_read_state", lambda *args: healthy if during_wait else failed)
    monkeypatch.setattr(command, "_target_reached", lambda *args: False)
    monkeypatch.setattr(command, "eval_float", lambda *args: 1)
    monkeypatch.setattr(command, "eval", lambda *args: True)
    command._final_values = {"previous success": 1}
    with pytest.raises(RuntimeError, match=f"is {status}"):
        command.execute()
    assert command._final_values == {}
    assert not command.timed_out


@pytest.mark.parametrize("plugin_class", [MotorControllerScanPlugin, MotorControllerSweepPlugin])
def test_scans_and_sweeps_abort_before_accepting_target(plugin_class, monkeypatch, qapp):
    controller = SimpleNamespace(
        connected_driver=None, get_limits=lambda: None,
        get_engine_state=lambda: SimpleNamespace(engine_status="error", reading=None)
    )
    plugin = plugin_class()
    monkeypatch.setattr(plugin, "_engine", lambda: controller)
    monkeypatch.setattr(plugin, "set_state", lambda value: None)
    monkeypatch.setattr(plugin, "is_at_target", lambda: True)
    with pytest.raises(RuntimeError, match="is error"):
        if isinstance(plugin, MotorControllerScanPlugin):
            plugin.ramp_to(1)
        else:
            next(plugin)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
