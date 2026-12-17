API reference
=============

Controller and panel
--------------------

.. autoclass:: stoner_measurement_pressure.controller.PressureControllerEngine
   :members:

.. autoclass:: stoner_measurement_pressure.panel.PressureControlPanel
   :members:

Instrument interfaces and drivers
---------------------------------

.. automodule:: stoner_measurement_pressure.instruments.pressure
   :members:

.. automodule:: stoner_measurement_pressure.instruments.mass_flow
   :members:

.. automodule:: stoner_measurement_pressure.instruments.leybold
   :members:

.. automodule:: stoner_measurement_pressure.instruments.leybold_protocol
   :members:

.. automodule:: stoner_measurement_pressure.instruments.mks
   :members:

.. automodule:: stoner_measurement_pressure.instruments.mks_protocol
   :members:

.. automodule:: stoner_measurement_pressure.instruments.simulated
   :members:

.. _pressure-steps:

Sequence steps
--------------

.. autoclass:: stoner_measurement_pressure.plugins.monitor.PressureMonitorPlugin

.. autoclass:: stoner_measurement_pressure.plugins.set_flow.PressureSetFlowCommand

.. autoclass:: stoner_measurement_pressure.plugins.gauge_channel.PressureGaugeChannelCommand
