"""Focused tests for the X-ray control panel and live geometry synoptic."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from qtpy.QtCore import QPointF
from qtpy.QtGui import QFont
from qtpy.QtWidgets import QInputDialog, QMessageBox
from stoner_measurement.ui.font_aware_tabs import FontAwareTabBar
from stoner_measurement.ui.widgets import VisaResourceStatus
from stoner_measurement_xray.controller import XrayControllerEngine, XrayMotionMode
from stoner_measurement_xray.panel import XrayControlPanel


@pytest.fixture
def panel(monkeypatch, managed_qt_widget):
    engine = XrayControllerEngine()
    monkeypatch.setattr(XrayControllerEngine, "_singleton", engine)
    widget = managed_qt_widget(XrayControlPanel())
    yield widget
    engine.shutdown()


def test_simulated_connection_updates_live_snapshot_and_synoptic(panel):
    panel._transport_combo.setCurrentText("Simulated")
    panel._on_connect()
    panel._engine.connected_driver.motion_time_scale = 0.0  # type: ignore[union-attr]
    panel._motion_enabled.setChecked(True)
    panel._mode_combo.setCurrentIndex(
        panel._mode_combo.findData(XrayMotionMode.COUPLED)
    )
    panel._offset_spin.setValue(1.0)
    panel._apply_motion_configuration()

    state = panel._engine.move_to(20.0)
    panel._on_state_updated(state)

    assert panel._theta_label.text() == "20.0000 deg"
    assert panel._two_theta_label.text() == "41.0000 deg"
    assert panel._geometry._theta_deg == pytest.approx(20.0)
    assert panel._geometry._two_theta_deg == pytest.approx(41.0)
    assert not panel._geometry.grab().isNull()


def test_panel_exposes_three_motion_sets(panel):
    assert [panel._mode_combo.itemData(index) for index in range(3)] == [
        XrayMotionMode.THETA,
        XrayMotionMode.COUPLED,
        XrayMotionMode.TWO_THETA,
    ]


def test_connection_tab_exposes_instruments_and_colours_device_status(panel):
    assert [
        panel._instrument_combo.itemText(index)
        for index in range(panel._instrument_combo.count())
    ] == ["Wharfedale", "Simulated"]

    panel._instrument_combo.setCurrentText("Simulated")
    assert panel._address_edit.text() == "Built-in simulator"
    assert panel._address_edit.isReadOnly()
    panel._on_connect()
    assert panel._address_edit.status is VisaResourceStatus.CONNECTED


def test_panel_exposes_locked_instrument_settings_tab(panel):
    assert isinstance(panel._tabs.tabBar(), FontAwareTabBar)
    assert [panel._tabs.tabText(index) for index in range(panel._tabs.count())] == [
        "Connection",
        "Control",
        "Instrument settings",
    ]
    assert not panel._settings_controls.isEnabled()
    assert panel._settings_code_reset.isHidden()
    assert panel._theta_min_spin.value() == pytest.approx(
        panel._engine.mechanics.theta.minimum_deg
    )
    assert panel._two_theta_max_spin.value() == pytest.approx(
        panel._engine.mechanics.two_theta.maximum_deg
    )


def test_instrument_settings_require_configured_code(panel, monkeypatch):
    warnings = []
    panel._engine.set_settings_unlock_code("operator-code")
    monkeypatch.setattr(
        QInputDialog,
        "getText",
        staticmethod(lambda *_args, **_kwargs: ("wrong", True)),
    )
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        staticmethod(lambda *_args, **_kwargs: warnings.append(_args[2])),
    )

    panel._toggle_settings_lock()

    assert not panel._settings_unlocked
    assert warnings == ["The settings code is incorrect."]

    monkeypatch.setattr(
        QInputDialog,
        "getText",
        staticmethod(lambda *_args, **_kwargs: ("operator-code", True)),
    )
    panel._toggle_settings_lock()

    assert panel._settings_unlocked
    assert panel._settings_controls.isEnabled()
    assert not panel._settings_code_reset.isHidden()
    assert panel._settings_lock_button.text() == "Lock settings"

    panel._toggle_settings_lock()
    assert not panel._settings_controls.isEnabled()
    assert panel._settings_code_reset.isHidden()


def test_unlocked_settings_save_mechanics_code_and_confirm_full_path(panel, monkeypatch):
    saved_path = Path("C:/Users/operator/AppData/Local/xray_controller.yaml")
    confirmations = []
    monkeypatch.setattr(panel._engine, "save_configuration", lambda: saved_path)
    monkeypatch.setattr(
        QMessageBox,
        "information",
        staticmethod(lambda *_args, **_kwargs: confirmations.append(_args[2])),
    )
    panel._set_settings_locked(False)
    panel._theta_steps_spin.setValue(500)
    panel._theta_min_spin.setValue(-45.0)
    panel._theta_max_spin.setValue(60.0)
    panel._theta_backlash_spin.setValue(25)
    panel._two_theta_steps_spin.setValue(250)
    panel._two_theta_min_spin.setValue(-10.0)
    panel._two_theta_max_spin.setValue(120.0)
    panel._two_theta_backlash_spin.setValue(30)
    panel._settings_timeout_spin.setValue(3.5)
    panel._new_settings_code.setText("replacement")
    panel._confirm_settings_code.setText("replacement")

    panel._on_settings_save()

    mechanics = panel._engine.mechanics
    assert mechanics.theta.steps_per_degree == 500
    assert mechanics.theta.minimum_deg == pytest.approx(-45.0)
    assert mechanics.theta.maximum_deg == pytest.approx(60.0)
    assert mechanics.theta.backlash_steps == 25
    assert mechanics.two_theta.steps_per_degree == 250
    assert mechanics.two_theta.minimum_deg == pytest.approx(-10.0)
    assert mechanics.two_theta.maximum_deg == pytest.approx(120.0)
    assert mechanics.two_theta.backlash_steps == 30
    assert panel._engine.connection_timeout_s == pytest.approx(3.5)
    assert panel._engine.verify_settings_unlock_code("replacement")
    assert confirmations == [f"Configuration saved to:\n{saved_path}"]


def test_connection_tab_exposes_live_polling_rate(panel):
    panel._polling_rate_spin.setValue(2.5)

    assert panel._engine.polling_rate_hz == pytest.approx(2.5)


def test_panel_count_time_tracks_engine_overrides_and_restoration(panel):
    panel._engine.set_count_duration(3.25)
    assert panel._duration_spin.value() == pytest.approx(3.25)

    panel._engine.set_count_duration(1.5)
    assert panel._duration_spin.value() == pytest.approx(1.5)


def test_synoptic_status_and_hide_action(panel):
    panel._instrument_combo.setCurrentText("Simulated")
    panel._on_connect()
    panel._engine.connected_driver.motion_time_scale = 0.0  # type: ignore[union-attr]
    panel._motion_enabled.setChecked(True)
    panel._apply_motion_configuration()

    state = panel._engine.move_to(2.0)
    panel._on_state_updated(state)

    assert "At target: yes" in panel._synoptic_at_target_label.text()
    assert "theta=1" in panel._synoptic_speed_label.text()
    assert "2-theta=2" in panel._synoptic_speed_label.text()
    panel.show()
    panel._hide_button.click()
    assert not panel.isVisible()


def test_synoptic_shows_latest_count_rate_in_top_right(panel):
    geometry = panel._geometry
    geometry.resize(500, 320)
    state = replace(panel._engine.get_engine_state(), count_rate_hz=1234.567)
    panel._on_state_updated(state)

    frame = geometry._count_rate_frame
    assert geometry._count_rate_value.text() == "1235"
    assert frame.x() == geometry.width() - frame.width() - 8
    assert frame.y() == 8


def test_positive_two_theta_draws_detector_clockwise_below_straight_through(panel):
    geometry = panel._geometry
    geometry.set_geometry(theta_deg=10.0, two_theta_deg=20.0, offset_deg=0.0)
    centre = QPointF(100.0, 100.0)

    detector = geometry._detector_position(centre, 50.0)

    assert detector.x() > centre.x()
    assert detector.y() > centre.y()


def test_synoptic_font_tracks_application_font_plus_two_points(panel):
    application_font = QFont(panel._geometry.font())
    application_font.setPointSizeF(11.0)
    panel._geometry.setFont(application_font)

    assert panel._geometry._synoptic_font().pointSizeF() == pytest.approx(13.0)


def test_synoptic_sample_is_half_the_original_length(panel):
    assert panel._geometry._SAMPLE_HALF_LENGTH == pytest.approx(21.0)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
