"""Keep Qt objects alive through teardown and isolate local rig settings."""

import gc
from threading import Event

import pytest
from qtpy.QtCore import QCoreApplication, QEvent
from qtpy.QtWidgets import QMessageBox

from stoner_measurement import resources
from stoner_measurement.core.plotting.service import PlotService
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


class _NullPlotDisplayHost:
    """Test-only display selection with the real renderer-free plotting service.

    Model Cartesian and polar selections without constructing any widgets.
    Requests complete with NO_DISPLAY rather than pretending to render data.
    """

    def __init__(self, engine: SequenceEngine) -> None:
        self.factory_id = "cartesian"
        self.service = PlotService(parent=engine)

    def select_display(self, factory_id: str, *, stop_event: Event | None = None) -> None:
        """Accept supported selections and propagate cancellation or missing IDs."""
        if stop_event is not None and stop_event.is_set():
            raise RuntimeError("Sequence stopped before selecting its display.")
        if factory_id not in {"cartesian", "polar"}:
            raise RuntimeError(f"Unknown test display factory: {factory_id!r}")
        self.factory_id = factory_id


@pytest.fixture
def null_plot_display_host(engine, monkeypatch):
    """Opt an engine into widget-free display selection for non-rendering tests."""
    host = _NullPlotDisplayHost(engine)
    monkeypatch.setattr(engine, "plot_display_host", host)
    monkeypatch.setattr(engine, "plot_client", host.service)
    yield host
    host.service.shutdown()
