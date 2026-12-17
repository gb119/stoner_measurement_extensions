# Stoner Measurement pressure and mass-flow control

This extension provides the pressure and mass-flow panel and chart, Leybold gauge drivers, MKS flow
drivers, simulators, and pressure monitor, flow setpoint and gauge channel sequence steps.

## Install and upgrade

For production installations, use the [Conda packages](../README.md#conda-packages).
The instructions below install from the Python project checkout.

Install the extension in the same Python environment as Stoner Measurement 0.10.0rc1 or later.
From this directory, install the extension and restart Stoner Measurement.

```powershell
conda run -n stoner_measurement python -m pip install .
```

Open **Engines → Pressure**. Existing `pressure_controller.yaml` settings, driver names, saved
sequences and generated scripts remain supported. The existing Preferences switch controls the
default instance. For an explicit controller profile use instance ID `pressure` and provider ID
`stoner_measurement.pressure`. Enablement changes take effect after restarting the application.

The gauge and mass-flow sessions can each use a simulator. See the
[operator guide source](docs/pressure_controllers.rst) for the chart and connection workflow.

## Test and build the guide

From the extension directory, use an environment with the supported core and a Qt binding.

```powershell
conda run -n stoner_measurement python -m pip install -e ".[test,docs]"
$env:QT_QPA_PLATFORM = "offscreen"
$env:QT_QPA_FONTDIR = "C:\Windows\Fonts"
conda run -n stoner_measurement python -m pytest
conda run -n stoner_measurement python -m sphinx -W -b html docs docs/_build/html
```
