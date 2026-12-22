# Motor control

The motor extension provides the Motor Control panel, **Set Position**, motor
scans and sweeps, the angle monitor, the motor simulator and the supported
Thorlabs drivers.

Install beside Stoner Measurement 0.10.0rc2 or later. For local development with
sibling checkouts, run this from the extensions repository.

```powershell
conda run -n stoner_measurement python -m pip install ../stoner_measurement ./motor
```

For the Thorlabs KDC101/KPRMTE, install `stoner-measurement-motor[kinesis]`
with pip, or use `./motor[kinesis]` with a source checkout. With Conda, use the
PyQt5 build of Stoner Measurement and install `pylablib` and `pyft232` in the
same environment.

Open **Engines → Motor**. Existing `motor_controller.yaml` settings, the
**Motor position** preference and saved motor steps carry forward. See the
[operator guide](docs/motor_controllers.rst) for connection and operation.
