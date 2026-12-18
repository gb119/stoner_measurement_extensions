# Motor control

The motor extension provides the Motor Control panel, **Set Position**, motor
scans and sweeps, and the angle monitor. It uses the instrument drivers supplied
by Stoner Measurement, including the simulator and supported Thorlabs stages.

Install beside Stoner Measurement 0.10.0rc2 or later. For local development with
sibling checkouts, run this from the extensions repository.

```powershell
conda run -n stoner_measurement python -m pip install ../stoner_measurement ./motor
```

Open **Engines → Motor**. Existing `motor_controller.yaml` settings, the
**Motor position** preference and saved motor steps carry forward. See the
[operator guide](docs/motor_controllers.rst) for connection and operation.
