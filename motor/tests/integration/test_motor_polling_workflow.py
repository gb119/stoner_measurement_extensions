"""Motor polling overrides apply only while a sequence is measuring."""

import pytest
from stoner_measurement.plugins.command.base import CommandPlugin
from stoner_measurement.scan import ListScanGenerator
from stoner_measurement.sweep import BaseSweepGenerator
from stoner_measurement_motor.controller.engine import MotorControllerEngine
from stoner_measurement_motor.instruments.simulated import SimulatedMotorController
from stoner_measurement_motor.plugins.scan import MotorControllerScanPlugin
from stoner_measurement_motor.plugins.sweep import MotorControllerSweepPlugin


class _FiniteSweep(BaseSweepGenerator):
    def iter_points(self):
        yield from [(0, 0.0, 0, False), (1, 1.0, 0, True), (2, 2.0, 0, True)]

    def config_widget(self, parent=None):
        raise NotImplementedError


class _Readback(CommandPlugin):
    value = 0.0

    def __init__(self):
        super().__init__()
        self.callback = lambda: None

    @property
    def name(self):
        return "readback"

    def execute(self):
        self.callback()

    def reported_values(self):
        return {"readback:Measured": "readback.value"}


@pytest.mark.parametrize("kind", ["scan", "sweep", "sweep_with_base_override"])
@pytest.mark.parametrize("path", ["direct", "generated"])
@pytest.mark.parametrize("outcome", ["Idle", "Error", "Stopped"])
def test_motor_polling_boost_is_scoped_to_measurement(
    engine, qtbot, null_plot_display_host, monkeypatch, kind, path, outcome
):
    motor = MotorControllerEngine()
    motor.set_polling_rate(4.0)
    try:
        motor.connect_instrument(SimulatedMotorController())
        if kind == "scan":
            axis = MotorControllerScanPlugin()
            axis.scan_generator = ListScanGenerator(stages=[(0.0, True)])
        else:
            axis = MotorControllerSweepPlugin()
            axis.sweep_generator = _FiniteSweep(state_sweep=axis, parent=axis)
        if kind == "sweep_with_base_override":
            axis.engine_polling_rate_hz = 6.0
        axis.instance_name = "motor_axis"
        axis.collect_data = False
        monkeypatch.setattr(axis, "_engine", lambda: motor)

        observed = []
        after_loop = []
        child = _Readback()
        after = _Readback()
        after.instance_name = "after_loop"

        def readback():
            observed.append(motor.effective_polling_rate_hz)
            if isinstance(axis, MotorControllerSweepPlugin):
                assert axis.effective_poll_period_seconds(0.0) == pytest.approx(0.1)
            if outcome == "Error":
                raise RuntimeError("motor measurement failed")
            if outcome == "Stopped":
                raise KeyboardInterrupt

        child.callback = readback
        after.callback = lambda: after_loop.append(motor.effective_polling_rate_hz)

        if path == "generated":
            for step in (axis, child, after):
                engine.add_plugin(step.instance_name, step)
            code = engine.generate_sequence_code([(axis, [child]), after], {})
            with qtbot.waitSignal(
                engine.status_changed, timeout=5000, check_params_cb=lambda status: status == outcome
            ):
                engine.run_script(code)
            qtbot.waitUntil(lambda: not engine.is_running, timeout=5000)
            assert after_loop == ([4.0] if outcome == "Idle" else [])
        elif outcome == "Error":
            with pytest.raises(RuntimeError, match="motor measurement failed"):
                axis.execute_sequence([child])
        elif outcome == "Stopped":
            with pytest.raises(KeyboardInterrupt):
                axis.execute_sequence([child])
        else:
            axis.execute_sequence([child])

        expected_points = 3 if outcome == "Idle" and kind != "scan" else 1
        assert observed == [10.0] * expected_points
        assert motor.effective_polling_rate_hz == 4.0
    finally:
        motor.shutdown()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
