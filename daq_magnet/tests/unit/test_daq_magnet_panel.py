"""Exercise the Control tab's readback cadence independently of the DAQ clock."""

from dataclasses import replace
from datetime import UTC, datetime
from time import monotonic
from types import SimpleNamespace

import pytest
from stoner_measurement_daq_magnet.engine import (
    DaqMagnetPublisher,
    DaqMagnetState,
    FieldOperationState,
    FieldSample,
)
from stoner_measurement_daq_magnet.instruments.profile import MagnetProfile
from stoner_measurement_daq_magnet.panel import DaqMagnetPanel


def test_control_readbacks_follow_polling_interval_during_waveform(managed_qt_widget, qtbot, qapp):
    sample = FieldSample(
        operation_id="ramp",
        index=0,
        segment=0,
        monotonic_time=monotonic(),
        timestamp=datetime.now(UTC),
        demand=0.0,
        output_voltage=0.0,
        field=0.0,
        supply_current=0.0,
        supply_voltage=0.0,
        source="measured",
        raw_volts=(),
        clock="DAQ sample clock",
    )
    service = SimpleNamespace(
        state=DaqMagnetState(connection="connected", sample=sample),
        publisher=DaqMagnetPublisher(),
        profile=MagnetProfile.from_settings({"max_sample_age": 2.0}),
        settings={},
        polling_interval=0.5,
        can_configure=False,
        stop=lambda: None,
    )
    panel = managed_qt_widget(DaqMagnetPanel(service))
    assert panel._readback_timer.interval() == 500
    assert panel.reading.text() == "0 T (measured)"
    latest = replace(sample, index=1, field=0.17, monotonic_time=monotonic())
    service.state = replace(
        service.state, sample=latest, owner="Manual", phase=FieldOperationState.GENERATING
    )
    service.publisher.updated.emit(service.state)
    qapp.processEvents()

    assert panel.stop_button.isEnabled()
    assert "generating" in panel.status.text()
    assert panel.chart._latest is latest
    assert panel.reading.text() == "0 T (measured)"
    qtbot.waitUntil(lambda: panel.reading.text() == "0.17 T (measured)")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
