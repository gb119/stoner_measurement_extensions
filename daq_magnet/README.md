# DAQ magnet control

This extension controls a single-axis laboratory magnet supply through NI-DAQmx.
It provides a launcher panel, **DAQ Set Field**, **DAQ Field Scan**, **DAQ Field Sweep**,
and **DAQ Field Monitor**. A simulator can run the same steps without hardware.

Install the extension in the same environment as Stoner Measurement 0.10.0rc2 or later.
To build both packages from sibling checkouts, run the following from the extensions repository.

```powershell
conda run -n stoner_measurement python -m pip install ../stoner_measurement ./daq_magnet
```

For a Conda install, use the `stoner_measurement_daq_magnet` package from the matching
[CI channel](../README.md#conda-packages).

Open **Preferences → Features**, select **Enable DAQ magnet**, save and restart.
Use **Configure…** to choose the simulator or set up the hardware. Existing DAQ
magnet profiles and saved sequence steps from bundled versions continue to work.
See the [operator guide](docs/daq_magnet.rst) for Hall readback, NI MAX channels,
tasks and scales, and hardware commissioning.

```powershell
conda run -n stoner_measurement python -m pytest daq_magnet/tests
```
