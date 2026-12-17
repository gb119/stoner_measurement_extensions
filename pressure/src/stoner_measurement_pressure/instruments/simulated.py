"""Simulated pressure gauge and mass-flow controllers."""

from __future__ import annotations

from stoner_measurement.instruments.protocol.scpi import ScpiProtocol
from stoner_measurement.instruments.transport.null_transport import NullTransport

from stoner_measurement_pressure.instruments.mass_flow import (
    MassFlowController,
    MassFlowControllerCapabilities,
)
from stoner_measurement_pressure.instruments.pressure import (
    PressureControllerCapabilities,
    PressureGaugeController,
    PressureReading,
    PressureRelayState,
    PressureSetpoint,
    PressureStatus,
    PressureUnit,
)


class SimulatedPressureGaugeController(PressureGaugeController):
    """Simple simulated pressure-gauge controller."""

    _CAPABILITIES: PressureControllerCapabilities = PressureControllerCapabilities(
        serial=True,
        pressure_query=True,
        remote_setpoints=True,
        remote_gauge_control=False,
        pump_control=False,
        analogue_only=False,
        max_channels=3,
        max_relays=2,
        interlocks=True,
    )

    def __init__(self, transport=None, protocol=None) -> None:
        super().__init__(
            transport=transport if transport is not None else NullTransport(),
            protocol=protocol if protocol is not None else ScpiProtocol(),
        )
        self._pressures: dict[int, float] = {1: 1.0e-3, 2: 5.0e-4, 3: 2.0e-5}
        self._gauge_enabled: dict[int, bool] = {1: True, 2: True, 3: True}
        self._interlocks: dict[str, bool] = {
            "Vacuum": True,
            "Cooling water": True,
            "Access door": True,
        }
        self._setpoints: dict[int, PressureSetpoint] = {
            1: PressureSetpoint(
                source_channel=1, lower=1.0e-4, upper=1.0e-2, unit=PressureUnit.MBAR
            ),
            2: PressureSetpoint(
                source_channel=2, lower=1.0e-5, upper=1.0e-3, unit=PressureUnit.MBAR
            ),
        }

    def identify(self) -> str:
        """Return a simulated instrument identity string."""
        return "Simulated,Pressure Gauge Controller,SIMPGC001,1.0"

    def read_pressure(self, channel: int) -> PressureReading:
        """Return a simulated pressure reading for *channel*."""
        if not self._gauge_enabled.get(channel, True):
            return PressureReading(
                channel=channel,
                value=None,
                unit=PressureUnit.MBAR,
                status=PressureStatus.SWITCHED_OFF,
            )
        value = self._pressures.get(channel, 1.0e-3)
        return PressureReading(
            channel=channel, value=value, unit=PressureUnit.MBAR, status=PressureStatus.OK
        )

    def read_all_pressures(self) -> dict[int, PressureReading]:
        """Return simulated pressure readings for all channels."""
        return {ch: self.read_pressure(ch) for ch in self._pressures}

    def get_gauge_type(self, channel: int) -> str | None:
        """Return a fixed simulated gauge type."""
        return "Pirani"

    def set_gauge_on(self, channel: int, enabled: bool) -> None:
        """Record the requested simulated gauge on/off state."""
        self._gauge_enabled[channel] = bool(enabled)

    def zero_gauge(self, channel: int) -> None:
        """No-op: gauge zeroing is not simulated."""

    def degas_gauge(self, channel: int, enabled: bool) -> None:
        """No-op: degas is not simulated."""

    def get_setpoint(self, index: int) -> PressureSetpoint:
        """Return the simulated setpoint for *index*."""
        return self._setpoints[index]

    def set_setpoint(self, index: int, setpoint: PressureSetpoint) -> None:
        """Store *setpoint* for *index*."""
        self._setpoints[index] = setpoint

    def read_relay(self, index: int) -> PressureRelayState:
        """Return a simulated relay state for *index*."""
        return PressureRelayState(index=index, state=False, raw_state=0)

    def set_relay(self, index: int, enabled: bool) -> None:
        """No-op: relay control is not simulated."""

    def read_interlocks(self) -> dict[str, bool]:
        """Return a copy of the simulated interlock states."""
        return dict(self._interlocks)

    def set_simulated_interlock(self, name: str, satisfied: bool) -> None:
        """Set one named simulated interlock to satisfied or tripped."""
        if name not in self._interlocks:
            raise KeyError(f"Unknown simulated interlock: {name!r}")
        self._interlocks[name] = bool(satisfied)

    def get_capabilities(self) -> PressureControllerCapabilities:
        """Return the static capability descriptor."""
        return self._CAPABILITIES


class SimulatedMassFlowController(MassFlowController):
    """Simple simulated mass-flow controller."""

    def __init__(self, transport=None, protocol=None) -> None:
        super().__init__(
            transport=transport if transport is not None else NullTransport(),
            protocol=protocol if protocol is not None else ScpiProtocol(),
        )
        self._actual_values: dict[int, float] = {1: 0.5, 2: 0.25}
        self._setpoints: dict[int, float] = {1: 0.5, 2: 0.25}
        self._ranges: dict[int, float] = {1: 10.0, 2: 10.0}
        self._units: dict[int, str] = {1: "sccm", 2: "sccm"}

    def identify(self) -> str:
        return "OpenAI,Simulated Mass Flow Controller,SIMMFC001,1.0"

    def read_actual_value(self, channel: int = 1) -> float:
        self.validate_channel(channel)
        target = self._setpoints.get(channel, 0.0)
        actual = self._actual_values.get(channel, target)
        actual += (target - actual) * 0.5
        self._actual_values[channel] = actual
        return actual

    def read_setpoint(self, channel: int = 1) -> float:
        self.validate_channel(channel)
        return self._setpoints.get(channel, 0.0)

    def set_setpoint(self, value: float, channel: int = 1) -> None:
        self.validate_channel(channel)
        self._setpoints[channel] = float(value)

    def read_unit(self, channel: int = 1) -> int | str:
        self.validate_channel(channel)
        return self._units.get(channel, "sccm")

    def set_unit(self, unit_code: int | str, channel: int = 1) -> None:
        self.validate_channel(channel)
        self._units[channel] = str(unit_code)

    def read_range(self, channel: int = 1) -> float:
        self.validate_channel(channel)
        return self._ranges.get(channel, 0.0)

    def set_range(self, full_scale: float, channel: int = 1) -> None:
        self.validate_channel(channel)
        self._ranges[channel] = float(full_scale)

    def get_capabilities(self) -> MassFlowControllerCapabilities:
        return MassFlowControllerCapabilities(
            channel_count=2,
            supports_unit_control=True,
            supports_range_control=True,
            supports_pressure_control=True,
        )
