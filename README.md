# Stoner Measurement controller extensions

This repository contains independently installable controller extensions for
[Stoner Measurement](https://github.com/gb119/stoner_measurement).

| Project | Conda package | Minimum core version |
| --- | --- | --- |
| [Pressure and mass flow](pressure/README.md) | `stoner_measurement_pressure` | `0.10.0rc1` |
| [X-ray diffractometer](xray/README.md) | `stoner_measurement_xray` | `0.10.0rc1` |

## Conda packages

Download the Conda channel artifact matching the core installation's Qt binding and extract it as
`conda-dist`. Install the desired extension into the existing Stoner Measurement environment.

```powershell
$channel = ([Uri](Resolve-Path -LiteralPath conda-dist).Path).AbsoluteUri
conda install -n stoner_measurement -c $channel stoner_measurement_pressure
conda install -n stoner_measurement -c $channel stoner_measurement_xray
```

CI builds core and both extension recipes, checks their metadata, and runs simulated workflows in a
fresh environment installed from the resulting channel. The artifact includes the core package and
both noarch extension packages. The workflow's `core_ref` input selects the accompanying core checkout.
Once published, use `-c phygbu` to install from the production Anaconda.org channel.

## Python wheels and development installs

From the collection root, install either extension into the same environment as core.

```powershell
conda run -n stoner_measurement python -m pip install ./pressure
conda run -n stoner_measurement python -m pip install ./xray
```

When testing a core version that has yet to be published, install both from their local checkouts in
one command. For example, use the following command with sibling repositories.

```powershell
conda run -n stoner_measurement python -m pip install ../stoner_measurement ./pressure
```

Each project has its own package metadata, tests, and operator documentation. CI builds wheels of
core and both extensions and checks the extensions individually and together on Windows with PyQt5
and PyQt6. Use the workflow's `core_ref` input to test a coordinated change against a core branch
or commit.

## Publish a release

Tag the extension version on the default branch, using a tag such as `pressure-v0.1.0` or `xray-v0.1.0`.
Run **Publish a controller extension** with that tag and a compatible `core_ref`. The workflow tests the tagged
commit before uploading the selected extension. It uses `PYPI_TOKEN` for PyPI and `ANACONDA` for Anaconda.org.
The default Anaconda.org owner is `phygbu`. Select a single registry to retry an upload there.
