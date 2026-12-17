# Stoner Measurement X-ray diffractometer

This optional extension adds the X-ray controller panel, legacy Wharfedale driver, simulator and
diffractometer scan, set and read steps to Stoner Measurement.

## Install and upgrade

For production installations, use the [Conda packages](../README.md#conda-packages).
The instructions below install from the Python project checkout.

Install into the same environment as Stoner Measurement 0.10.0rc1 or later. From this directory,
install the extension into the project's Conda environment.

```powershell
conda run -n stoner_measurement python -m pip install .
```

Restart Stoner Measurement and open **Engines → X-ray**. An existing `features/xray` preference
controls the default `xray` instance unless the active controller profile explicitly configures it.
Use `xray` as the instance ID and `stoner_measurement.xray` as the provider ID in profiles. Changes
to controller enablement take effect on restart. The extension reads the existing machine-local
`xray_controller.yaml` and supports the original sequence JSON and generated script class paths.

Choose **Simulated** in the panel to try the scan, set and read steps without the instrument. The
legacy USB driver uses the system FTDI D2XX library through Stoner's transport.

## Test and build the guide

From this directory, use an environment with the supported core package, a Qt binding, and this
extension installed with its test and docs dependencies.

```powershell
conda run -n stoner_measurement python -m pip install -e ".[test,docs]"
$env:QT_QPA_PLATFORM = "offscreen"
$env:QT_QPA_FONTDIR = "C:\Windows\Fonts"
conda run -n stoner_measurement python -m pytest
conda run -n stoner_measurement python -m sphinx -b html docs docs/_build/html
```

See the [operator guide source](docs/xray_diffractometer.rst) for controller settings and workflow.
