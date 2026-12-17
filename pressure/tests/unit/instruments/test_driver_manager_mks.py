"""Focused tests for MKS instrument-driver discovery."""

from __future__ import annotations

import pytest
from stoner_measurement_pressure.instruments.mass_flow import MassFlowController

from stoner_measurement.instruments import InstrumentDriverManager


class TestMKSDriverDiscovery:
    def test_discover_finds_mks_drivers(self):
        manager = InstrumentDriverManager()
        manager.discover()
        discovered = manager.driver_classes
        assert "MKSPR4000BS" in discovered
        assert "MKSPSR1A" in discovered
        assert "MKSPSR4A" in discovered
        aliases = {
            "mks_pr4000b_s": "MKSPR4000BS",
            "mks_psr1a": "MKSPSR1A",
            "mks_psr4a": "MKSPSR4A",
        }
        for key, name in aliases.items():
            assert discovered[key] is discovered[name]

    def test_drivers_by_type_filters_mass_flow_controllers(self):
        manager = InstrumentDriverManager()
        manager.discover()
        controllers = manager.drivers_by_type(MassFlowController)
        assert "MKSPR4000BS" in controllers
        assert "MKSPSR1A" in controllers
        assert "MKSPSR4A" in controllers


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
