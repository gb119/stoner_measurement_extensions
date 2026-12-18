DAQ magnet control
==================

The DAQ magnet provider controls an externally regulated, single-axis supply.
Its panel, steps and displays borrow the same service. Closing the panel
leaves it running. **Stop Ramp** requests an operation stop. **Make Safe**
ramps to the configured safe field and checks the readback.

Enable the controller
---------------------

Install ``stoner-measurement-daq-magnet`` in the Stoner Measurement environment.
Open **Preferences → Features** and select **Enable DAQ magnet**. The extension
uses the simulator until you configure a hardware profile.
Save Preferences and restart Stoner. Open the
**DAQ magnet** panel from **Engines** or its toolbar button. The simulator
allocates no NI tasks.

Use **Connection** to select the backend, set the calibration revision and
polling interval, and connect or disconnect. **Connect** uses the current edits
for that session. Use **Save Settings** on **Connection** to keep the settings
for the next launch. The polling interval sets how often **Control** refreshes
its readbacks. The service caps the idle wait between backend reads at half
the maximum sample age. Set **Field readback sample rate** and **Field readback
samples** under **Configuration → Limits**. The defaults of 5 kHz and 100
samples give a 20 ms average, one 50 Hz mains cycle. Use one sample for an
on-demand read or choose a clocked burst of up to one second.

Idle and settling reads average the field sensor input in DAQ volts before
calibration, or the current input when the field is estimated from coil current.
Programming feedback uses the latest sample in the burst. During generation,
readbacks and output share the **Waveform sample rate** for sample-by-sample
sweep timing.

Use **Control** for live readback, **Ramp and Hold**, **Stop Ramp**,
**Verify Output** and **Make Safe**. The **Chart** shows field, demand,
programming feedback and available supply readbacks. Select a duration, toggle
series in the legend or clear the visible history. Enable **Write data to Trace**
to record to a named trace in Stoner Measurement. Closing or hiding the panel
keeps the service and recording running.

Select the instance in each step's settings. **DAQ Set Field** can wait for settling.
**DAQ Field Scan** starts children only after a fresh settled reading. Its
explicit skip option records recoverable timeouts under ``skipped_points``.
**DAQ Field Monitor** returns NaN for stale or missing readings.

Sweep data and timing
---------------------

**DAQ Field Sweep** takes multisegment targets in T and rates in T/s. The
worker advances the finite waveform independently of nested measurements.
Transit segments skip the children. Collected points use the mean of field
samples within the child's host-time acquisition window. Short windows can
use a fresh opening sample. Cross-segment and unmatched windows retain their
association status and a NaN field coordinate.

The ``field_samples`` trace retains measured field, demand, supply telemetry,
programming-voltage feedback, UTC and host monotonic timestamps, sample index,
segment, clock and operation ID. Hardware determines sample spacing. The
monotonic anchor is recorded near software start. Use a verified clock
mapping or trigger identity to correlate exposures that require hardware-level
timing.

Hardware profile and commissioning
----------------------------------

Select **NI-DAQmx** on the **Connection** tab of the controller panel. The
editor discovers physical channels, global virtual channels, saved NI MAX tasks
and scales. Open **Configuration → Channels** and use **Refresh NI MAX** after
making changes in MAX. Disconnect before changing the hardware profile.

In **Channels**, select the programming output and a separate programming
voltage readback. Select a field input for a Hall sensor or other magnetometer.
The optional supply current and voltage inputs report telemetry in A and V.
A calibrated current readback can supply a labelled field estimate using either
the NI MAX **Supply-to-field scale** in **Limits** or the manual coil-current
conversion.

For a supply with separate current and voltage programming inputs, select
**Supply current** on **Connection**. In **Configuration → Channels →
Programming output**, select the current programming channel and choose a
second DAQ channel under **Fixed output** for the supply's voltage limit. Enter
its value and range in raw DAQ volts. The editor starts with a 5 V setpoint,
and selecting **None** omits the second output from future tasks. Use two distinct outputs on
the same DAQ device.

Connecting reads back the existing supply state. The fixed voltage is applied
from the first sample of each field operation and shares the programming
output's sample clock. A **Make Safe** ramp also uses the configured fixed
voltage. **Verify Output** checks the main programming feedback.
During commissioning, measure the fixed output through a ramp, after completion
and Stop, and between ramps. Output retention after a finite task depends on the
DAQ device. See the `NI stopped-task behaviour note
<https://knowledge.ni.com/KnowledgeArticleDetails?id=kA00Z000000g05ZSAQ&l=en-GB>`_.

For each analogue signal, choose a physical channel, a global virtual channel,
or an individual voltage channel from a MAX saved task. Stoner reads the MAX
channel definition and any attached scale. It creates its own finite, clocked
tasks using the configured voltage limits and timing. Set an explicit scale to
override the attached scale. Select the terminal configuration for a physical
AI or inherit it from a MAX channel.

Use a volt-to-tesla scale for the field sensor, a volt-to-amp scale for current
readback, and volt-to-volt scales for voltage readbacks. The programming output
scale can map DAQ volts directly to tesla, or to amperes or volts according to
the selected **Supply programming mode**. For the latter case, **Limits** also
provides the supply-to-field calibration. Stoner reads linear, range, table,
and polynomial NI scales and validates that output conversions are invertible
over the configured range. It retains raw voltage values for limit checks and
verifies the held output in volts. Existing manual linear calibrations remain
available. Use an identity manual gain and offset with a named AI scale.

Enter the field limits, safe field, ramp and sample rates, and settling and
feedback limits for the rig. The optional **AI sample clock** selects a verified
clock route. Set the calibration revision and confirm commissioning on
**Connection** after verifying the physical setup. You can save a profile
while commissioning is pending. Connecting requires the commissioning checkbox.

On Stop, the worker aborts the task and verifies the resulting held voltage.
An uncertain output blocks further moves until **Verify Output** succeeds.
Commission completion, Stop, Make Safe, disconnect and recovery on the actual
supply with its independent hardware protection. Measure time to task abort
and time to confirmed output separately.

On **Reversal**, tick **Use a unipolar supply with a reversing unit** to edit
its settings. Select a polarity output, hardware permission input and polarity
position input. Each level checkbox becomes available once its line is
selected. The reversing unit also requires calibrated coil current. Set the
switching current and confirmation timeout. For separate pulse directions,
select the negative output and set the pulse duration.
The service checks
zero programming output, field, current and permission before switching.
Bench-test the reversing unit and its interlocks before enabling it.

The service reserves DAQ channels and timing resources while it owns the
output. DAQmx Set, Point Scan and Trace steps participate in the same
process-local reservations. Use a verified nonconflicting acquisition task,
such as one on a separate device, during a field sweep.
