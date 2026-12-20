# Stoner Measurement controller extensions

[![Run Tests][tests-badge]][tests-workflow]
[![Codacy grade][codacy-badge]][codacy-dashboard]

[tests-badge]: https://github.com/gb119/stoner_measurement_extensions/actions/workflows/tests.yml/badge.svg
[tests-workflow]: https://github.com/gb119/stoner_measurement_extensions/actions/workflows/tests.yml
[codacy-badge]: https://app.codacy.com/project/badge/Grade/24485207cd474d73bd5af52feaa0d705
[codacy-dashboard]: https://app.codacy.com/gh/gb119/stoner_measurement_extensions/dashboard


This repository contains independently installable controller extensions for
[Stoner Measurement](https://github.com/gb119/stoner_measurement).

| Project | Conda package | Minimum core version | PyPI | Conda |
| --- | --- | --- | --- | --- |
| [Pressure and mass flow](pressure/README.md) | `stoner_measurement_pressure` | `0.10.0rc1` | [![Pressure PyPI version][pressure-pypi-badge]][pressure-pypi] | [![Pressure Conda version][pressure-conda-badge]][pressure-conda] |
| [X-ray diffractometer](xray/README.md) | `stoner_measurement_xray` | `0.10.0rc1` | [![X-ray PyPI version][xray-pypi-badge]][xray-pypi] | [![X-ray Conda version][xray-conda-badge]][xray-conda] |
| [DAQ magnet control](daq_magnet/README.md) | `stoner_measurement_daq_magnet` | `0.10.0rc2` | | |
| [Motor control](motor/README.md) | `stoner_measurement_motor` | `0.10.0rc2` | | |

The PyPI and Conda badges will display versions after the first package releases.

[pressure-pypi-badge]: https://img.shields.io/pypi/v/stoner-measurement-pressure?label=PyPI
[pressure-pypi]: https://pypi.org/project/stoner-measurement-pressure/
[pressure-conda-badge]: https://img.shields.io/conda/v/phygbu/stoner_measurement_pressure?label=Conda
[pressure-conda]: https://anaconda.org/phygbu/stoner_measurement_pressure
[xray-pypi-badge]: https://img.shields.io/pypi/v/stoner-measurement-xray?label=PyPI
[xray-pypi]: https://pypi.org/project/stoner-measurement-xray/
[xray-conda-badge]: https://img.shields.io/conda/v/phygbu/stoner_measurement_xray?label=Conda
[xray-conda]: https://anaconda.org/phygbu/stoner_measurement_xray

## Conda packages

Download the Conda channel artifact matching the core installation's Qt binding and extract it as
`conda-dist`. Install the desired extension into the existing Stoner Measurement environment.

```powershell
$channel = ([Uri](Resolve-Path -LiteralPath conda-dist).Path).AbsoluteUri
conda install -n stoner_measurement -c $channel stoner_measurement_pressure
conda install -n stoner_measurement -c $channel stoner_measurement_xray
conda install -n stoner_measurement -c $channel stoner_measurement_daq_magnet
conda install -n stoner_measurement -c $channel stoner_measurement_motor
```

CI builds core and the extension recipes, checks their metadata, and runs simulated workflows in a
fresh environment installed from the resulting channel. The artifact includes the core package and
the noarch extension packages. The workflow's `core_ref` input selects the accompanying core checkout.
Once published, use `-c phygbu` to install from the production Anaconda.org channel.

## Installed help

Open **Help → Extension Guides** in Stoner Measurement after installing an extension.
On Windows, current builds open a compiled guide. The operator guide is the opening
topic, and **Sequence commands** links to the individual plugin references grouped
by type. The standalone HTML operator guide is also bundled for other platforms and
older versions of Stoner Measurement.

On Windows, build the compiled guides before making local wheel or Conda packages.
Install Microsoft HTML Help Workshop and use the Stoner Measurement environment with
Sphinx and a Qt binding. From this repository's root, run the following command.

```powershell
conda run -n stoner_measurement python scripts/build_extension_help.py
```

Pass one or more project names, such as `motor` or `daq_magnet`, to build selected
guides. Use `--hhc` to specify the compiler path. The build checks that each registered
sequence plugin has a linked topic and stages `guide.chm` in each package. The wheel
and Conda workflows compile the guides before packaging.

## Python wheels and development installs

From the collection root, install the desired extension into the same environment as core.

```powershell
conda run -n stoner_measurement python -m pip install ./pressure
conda run -n stoner_measurement python -m pip install ./xray
conda run -n stoner_measurement python -m pip install ./daq_magnet
conda run -n stoner_measurement python -m pip install ./motor
```

When testing a core version that has yet to be published, install both from their local checkouts in
one command. For example, use the following command with sibling repositories.

```powershell
conda run -n stoner_measurement python -m pip install ../stoner_measurement ./pressure
```

Each project has its own package metadata, tests, and operator documentation. CI builds wheels of
core and the extensions and checks the extensions individually and together on Windows with PyQt5
and PyQt6. Use the workflow's `core_ref` input to test a coordinated change against a core branch
or commit.

## Publish a release

Tag the extension version on the default branch, using a tag such as `pressure-v0.1.0`, `xray-v0.1.0` or `daq_magnet-v0.1.0`.
Run **Publish a controller extension** with that tag and a compatible `core_ref`. The workflow tests the tagged
commit before uploading the selected extension. It uses `PYPI_TOKEN` for PyPI and `ANACONDA` for Anaconda.org.
The default Anaconda.org owner is `phygbu`. Select a single registry to retry an upload there.
