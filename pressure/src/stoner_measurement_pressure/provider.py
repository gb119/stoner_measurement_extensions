"""Register the pressure and mass-flow service with the launcher."""

from stoner_measurement.core.builtin_controller_adapter import (
    controller_status,
    subscribe_controller,
    subscribe_controller_notice,
)
from stoner_measurement.core.controller_providers import ControllerProvider

from stoner_measurement_pressure.icon import make_pressure_icon

PRESSURE_PROVIDER_ID = "stoner_measurement.pressure"
PRESSURE_INSTANCE_ID = "pressure"


def controller_for(sequence_engine, engine_type):
    """Borrow the launcher service or use the standalone pressure controller."""
    if getattr(sequence_engine, "controller_registry", None) is not None:
        return sequence_engine.require_controller(PRESSURE_INSTANCE_ID, engine_type)
    return engine_type.instance()


def _create_service(_settings):
    from stoner_measurement_pressure.controller import PressureControllerEngine

    return PressureControllerEngine.instance(managed_by_host=True)


def _create_panel(service, _context):
    from stoner_measurement_pressure.panel import PressureControlPanel

    return PressureControlPanel(engine=service)


PRESSURE_PROVIDER = ControllerProvider(
    provider_id=PRESSURE_PROVIDER_ID,
    name="Pressure",
    create_service=_create_service,
    create_panel=_create_panel,
    toolbar=True,
    multiple_instances=False,
    status=controller_status,
    subscribe=subscribe_controller,
    subscribe_notice=subscribe_controller_notice,
    connect=lambda service: service.connect_preferred_driver(),
    disconnect=lambda service: service.disconnect_instrument(),
    stop=lambda service: service.stop(),
    make_safe=lambda service: service.make_safe(),
    toolbar_icon=make_pressure_icon,
    background_panel=True,
)
