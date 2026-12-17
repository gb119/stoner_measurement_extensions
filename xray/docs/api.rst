API reference
=============

Controller and panel
--------------------

.. autoclass:: stoner_measurement_xray.controller.XrayControllerEngine
   :members:

.. autoclass:: stoner_measurement_xray.panel.XrayControlPanel
   :members:

Instruments and protocol
------------------------

.. automodule:: stoner_measurement_xray.instruments.contract
   :members:

.. automodule:: stoner_measurement_xray.instruments.protocol
   :members:

.. autoclass:: stoner_measurement_xray.instruments.LegacyXrayDiffractometer
   :members:

.. autoclass:: stoner_measurement_xray.instruments.SimulatedXrayDiffractometer
   :members:

.. _diffractometer-steps:

Sequence steps
--------------

.. autoclass:: stoner_measurement_xray.plugins.scan.XrayDiffractometerScanPlugin

.. autoclass:: stoner_measurement_xray.plugins.set_angle.SetDiffractometerCommand

.. autoclass:: stoner_measurement_xray.plugins.read.ReadDiffractometerCommand
