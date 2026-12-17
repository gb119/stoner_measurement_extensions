"""Keep Qt objects alive through teardown and isolate local rig settings."""

import gc

import pytest
from qtpy.QtCore import QCoreApplication, QEvent
from qtpy.QtWidgets import QMessageBox

from stoner_measurement import resources
from stoner_measurement.core.sequence_engine import SequenceEngine


@pytest.fixture(autouse=True)
def isolate_user_settings(monkeypatch, tmp_path):
    monkeypatch.setattr(resources, "user_config_root", lambda: tmp_path / "user-config")
    for name in ("warning", "critical", "information"):
        monkeypatch.setattr(QMessageBox, name, lambda *args, **kwargs: None)


@pytest.fixture
def engine(qapp):
    sequence_engine = SequenceEngine()
    yield sequence_engine
    sequence_engine.shutdown()


@pytest.fixture
def managed_qt_widget(qapp):
    widgets = []

    def retain(widget):
        widgets.append(widget)
        return widget

    yield retain

    for widget in reversed(widgets):
        widget.close()
    qapp.processEvents()
    for widget in reversed(widgets):
        widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()
    widgets.clear()
    gc.collect()


@pytest.fixture
def managed_plugin_config_tabs(managed_qt_widget):
    def create(plugin):
        tabs = plugin.config_tabs()
        for _title, page in tabs:
            managed_qt_widget(page)
        return tabs

    return create


@pytest.fixture
def managed_measurement_app(managed_qt_widget):
    """Shut down the application and its providers before disposing Qt views."""
    from stoner_measurement.app import MeasurementApp

    apps = []

    def launch():
        app = managed_qt_widget(MeasurementApp())
        apps.append(app)
        return app

    yield launch

    for app in reversed(apps):
        app.shutdown()
