# Exploratory IMU reconstruction

Source: `imu_20261130T192551_927197Z_86c94554.csv`. 445 samples over 8.879 seconds.

![Six-axis signals](signals.png)

![Approximate trajectories](trajectory.png)

These are integration diagnostics, not a recovered letter or verified pen-tip path.
The label A is supplied by the user and is not used to shape the result.

Method: integrate RAW gyro (not delta gyro) using rotation matrices, rotate RAW
acceleration to the initial sensor frame, subtract the first acceleration vector
as the gravity reference, then integrate twice with measured time intervals.
The first sample is assumed stationary; this is not established by pressing START.
Initial velocity is assumed zero. Gyro bias is not calibrated. Absolute heading,
paper plane, pen contact, and sensor-to-tip offset are unknown.

Top plots show unconstrained integration. Bottom plots additionally assume zero
final velocity and subtract a linear velocity drift. This constraint can change
the shape and is invalid if recording ends while moving. It does not establish
that the resulting path is accurate. No closure or letter-shape fitting is used.

`estimated_trajectory.csv` stores both estimates in meters; `report.json` records
the data checks and estimated extents. The original CSV and JSON are unchanged.

For reliable written-letter ground truth, compare with a camera image or tracked
pen-tip positions. Repeated labeled IMU recordings can be used for classification
without claiming accurate position reconstruction.

Reference: [Woodman, An introduction to inertial navigation](https://www.cl.cam.ac.uk/techreports/UCAM-CL-TR-696.html).
