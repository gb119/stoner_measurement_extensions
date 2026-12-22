"""Register the motor controller with the Stoner Measurement launcher."""

from stoner_measurement.core.builtin_controller_adapter import (
    controller_status,
    legacy_controller,
    subscribe_controller,
)
from stoner_measurement.core.controller_providers import ControllerProvider

from stoner_measurement_motor.icon import make_motor_icon

MOTOR_INSTANCE_ID = "motor_position"
MOTOR_PROVIDER_ID = "stoner_measurement.motor"


def motor_engine(sequence_engine, engine_type):
    """Borrow the configured motor or use the standalone engine outside the launcher."""
    registry = getattr(sequence_engine, "controller_registry", None)
    if registry is not None:
        for instance in registry.instances:
            if instance.provider_id == MOTOR_PROVIDER_ID:
                return registry.require(instance.instance_id, engine_type)
    return legacy_controller(sequence_engine, MOTOR_INSTANCE_ID, engine_type)


def _create_service(_settings):
    from stoner_measurement_motor.controller import MotorControllerEngine

    return MotorControllerEngine.instance(managed_by_host=True)


def _create_panel(service, _context):
    from stoner_measurement_motor.panel import MotorControlPanel

    return MotorControlPanel(engine=service)


MOTOR_PROVIDER = ControllerProvider(
    provider_id=MOTOR_PROVIDER_ID,
    name="Motor",
    create_service=_create_service,
    create_panel=_create_panel,
    toolbar=True,
    multiple_instances=False,
    status=controller_status,
    subscribe=subscribe_controller,
    is_safe=lambda service: service.is_safe,
    connect=lambda service: service.connect_preferred_driver(),
    disconnect=lambda service: service.disconnect_instrument(),
    stop=lambda service: service.stop(),
    make_safe=lambda service: service.make_safe(),
    toolbar_icon=make_motor_icon,
    background_panel=True,
)
