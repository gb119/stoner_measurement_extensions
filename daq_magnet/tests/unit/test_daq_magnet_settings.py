"""Exercise the DAQ magnet profile editor with a simulated NI MAX inventory."""

import pytest
from stoner_measurement.ui.widgets.daqmx_task_widget import (
    DaqmxDeviceInfo,
    DaqmxSystemInfo,
)
from stoner_measurement_daq_magnet.instruments.profile import Reversal
from stoner_measurement_daq_magnet.settings import DaqMagnetSettings


def test_reversal_requires_lines_and_enables_only_applicable_controls(managed_qt_widget, qtbot):
    output, negative, permission, position = (f"Dev1/port0/line{i}" for i in range(4))
    snapshot = DaqmxSystemInfo(devices=(
        DaqmxDeviceInfo("Dev1", digital_outputs=(output, negative), digital_inputs=(permission, position)),
    ))
    editor = managed_qt_widget(
        DaqMagnetSettings(
            {"backend": "nidaqmx", "output": "Dev1/ao0", "feedback": "Dev1/ai0"},
            discover=lambda: snapshot,
        )
    )
    managed_qt_widget(editor.connection_page)
    editor.tabs.setCurrentWidget(editor._reversal_page)
    editor.discover_if_needed()
    lines = editor.reversal_lines
    checks = editor.reversal_values
    numbers = editor.reversal_numbers
    qtbot.waitUntil(lambda: lines["output"].findData(output) >= 0)
    assert all(not widget.isEnabled() for widget in (*lines.values(), *checks.values(), *numbers.values()))
    assert "reversal" not in editor.collect({})

    editor.reverse.setChecked(True)
    assert lines["output"].isEnabled()
    assert lines["output"].currentIndex() == -1
    assert lines["output"].findText("None") == -1
    assert not any(check.isEnabled() for check in checks.values())
    with pytest.raises(ValueError, match="polarity output"):
        editor.collect({})

    lines["output"].setCurrentIndex(lines["output"].findData(output))
    assert checks["positive_level"].isEnabled()
    assert not checks["permission_level"].isEnabled()
    assert not checks["positive_feedback"].isEnabled()
    with pytest.raises(ValueError, match="hardware permission input"):
        editor.collect({})
    lines["permission"].setCurrentIndex(lines["permission"].findData(permission))
    lines["position"].setCurrentIndex(lines["position"].findData(position))
    assert all(check.isEnabled() for check in checks.values())
    assert not numbers["pulse_seconds"].isEnabled()

    lines["negative_output"].setCurrentIndex(lines["negative_output"].findData(negative))
    assert numbers["pulse_seconds"].isEnabled()
    numbers["pulse_seconds"].setValue(0.02)
    assert Reversal.from_settings(editor.collect({})["reversal"]).pulse_seconds == pytest.approx(0.02)

    lines["negative_output"].setCurrentIndex(lines["negative_output"].findData(""))
    assert not numbers["pulse_seconds"].isEnabled()
    assert Reversal.from_settings(editor.collect({})["reversal"]).pulse_seconds == 0
    editor.reverse.setChecked(False)
    assert not checks["positive_level"].isEnabled()
    assert "reversal" not in editor.collect({})


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
