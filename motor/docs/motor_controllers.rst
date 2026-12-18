Motor controllers
=================

Install ``stoner-measurement-motor`` in the Stoner Measurement environment.
Enable **Motor position** in **Preferences → Features**, then restart if you
changed the preference. Open **Engines → Motor** or its toolbar button to
operate the stage through the shared motor controller.

Connection
----------

**Connection** selects the driver and its supported transport. Depending on
the driver, supply a serial port, VISA/GPIB resource, network endpoint, or
Kinesis controller serial number. The simulator uses the null
transport for hardware-free operation. Set the polling rate here; **Disabled**
retains the connection while stopping automatic reads.

Connect from this page, then use **Save Settings to YAML** to retain the rig's
settings. The main-window **Motor** status indicator also offers Connect and
Disconnect using the saved settings.

Movement and readback
---------------------

**Control** provides target angle, velocity, acceleration, direction, explicit
reads and the movement operations advertised by the driver. Homing and
direction behaviour depend on the controller. The dial displays readback;
dragging it does not command movement.

.. figure:: _static/screenshots/controller-motor.png
   :alt: Dark Motor Control panel showing the target, velocity, acceleration, direction and angle readback for a simulated stage.
   :width: 100%

   Motor controls with the simulated stage.

Hiding the panel leaves the stage session connected. Disconnect explicitly
when finished, and check actual travel limits and movement directions on the
rig before using a new hardware configuration.

Sequences and results
---------------------

**Set Position** moves to an angle. **Motor Controller Scan** visits discrete
angles, **Motor Controller Sweep** moves during acquisition, and **Motor Angle
Monitor** records readbacks. All four use the same engine as the panel. Use the
simulator to check the sequence without a stage. **Make Safe** can send the
connected motor home.
