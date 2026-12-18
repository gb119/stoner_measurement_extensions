Pressure and flow controllers
=============================

The Pressure Control panel combines gauge readings and mass-flow control in a
shared engine. Open it from **Engines > Pressure** or its toolbar button.
The `core controller guide <https://gb119.github.io/stoner_measurement/rig_controls.html>`_
explains the common engine and status-bar controls.

Gauge and mass-flow connections
-------------------------------

**Connection** has separate instrument sections for the pressure controller
and optional mass-flow controller. Choose the driver, transport and address
for each device. Their sessions are independent; **Save Settings to YAML**
persists both sets of preferences.

.. figure:: _static/screenshots/controller-pressure-connection.png
   :alt: Dark Pressure Control connection page with separate gauge and mass-flow controller connection forms.
   :width: 100%

   The two connection forms, shown with simulated instruments.

The main-window **Pressure** indicator connects or disconnects the preferred
pressure gauge. It leaves the independent mass-flow session unchanged. Use
the panel's mass-flow connection controls to connect or disconnect that device.
Disabling polling retains the connections and permits explicit reads.

Channels, flow and monitoring
-----------------------------

**Control** shows the gauge channels and available channel controls, flow
setpoints and actual flow, plus any interlocks or remote controls advertised
by the selected devices. A pressure read and a flow setpoint are different
operations: choose the device and channel that own the required capability.
Units and optional controls follow the selected driver.

.. figure:: _static/screenshots/controller-pressure.png
   :alt: Dark Pressure Control Monitor page showing simulated gauge readings and mass-flow control rows.
   :width: 100%

   Channel monitoring and flow controls with the simulators.

**Chart** keeps a live history of pressure and flow; pressure uses a logarithmic
axis. Hiding the panel leaves the engine and connected instruments running.
The panel's live chart is separate from saved sequence results.

Sequences and results
---------------------

* **Pressure Monitor** records gauge and mass-flow readings alongside a
  measurement. Choose the channels and outputs on **Settings**. Enable
  **Force fresh controller poll** when each read needs a new hardware update.
* **Set Flow** sets a target on one mass-flow channel. The controller supplies
  the flow units. Set **Wait expression** to wait for actual flow to enter the
  configured tolerance.
* **Set Gauge Channel** enables or disables a controllable gauge channel. Use
  **Pressure Monitor** to record the resulting gauge state.

Simulators
----------

The simulated pressure gauge supplies three channels in mbar, two stored
relay setpoints and named interlocks. Relay readback is fixed. Use
``set_simulated_interlock(name, satisfied)`` to exercise interlock handling.

The simulated mass-flow controller supplies two channels with setpoints,
units and range settings. Each actual-value read moves halfway towards the
requested setpoint. The default unit is sccm.
