"""Register the diffractometer with the Stoner Measurement launcher."""

from stoner_measurement.core.builtin_controller_adapter import (
    controller_status,
    subscribe_controller,
    subscribe_controller_notice,
)
from stoner_measurement.core.controller_providers import ControllerProvider

from stoner_measurement_xray.icon import make_xray_icon

XRAY_PROVIDER_ID = "stoner_measurement.xray"
XRAY_INSTANCE_ID = "xray"


def _create_service(_settings):
    from stoner_measurement_xray.controller import XrayControllerEngine

    return XrayControllerEngine.instance(managed_by_host=True)


def _create_panel(service, _context):
    from stoner_measurement_xray.panel import XrayControlPanel

    return XrayControlPanel(engine=service)


XRAY_PROVIDER = ControllerProvider(
    provider_id=XRAY_PROVIDER_ID,
    name="X-ray",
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
    toolbar_icon=make_xray_icon,
)
