# Inter-MCU protocol, version 1

57600 baud, 8N1. The HMI is the only master. The two slaves share the return line and
drive it only while answering. Codes and layouts: `common/fsd_proto.h`,
`common/fsd_codes.h`.

`A5 | version | dst | src | type | request ID (2) | length | payload | CRC (2)`

CRC-16/CCITT-FALSE from version to the end of the payload. Little-endian. Nodes:
1 HMI, 2 control, 3 measurement. A gap over 5 ms ends a frame. A reply repeats the
request ID; anything else is ignored.

| Request | To | Reply | Purpose |
|---|---|---|---|
| 10 CTRL_POLL | control | 11 STATUS | Stop flag, measurement data with its age |
| 12 CTRL_CMD | control | 13 ACK | Start, fault reset |
| 14 PARAM_GET | control | 16 VALUE | Value, limits, confirmed flag |
| 15 PARAM_SET | control | 16 VALUE | Access-checked, range-checked, stored before the reply |
| 17 MEAS_CFG_GET | control | 18 MEAS_CFG | Scaling block |
| 20 MEAS_POLL | measurement | 21 DATA | Scaling block, control state |

- **Start and reset** carry the control MCU's session number and its last reported
  clock. They are refused if older than 400 ms or from before a reset, and are never
  repeated automatically.
- **Stop** is a level in every poll until the control MCU reports that it has stopped.
- **Parameter writes** are retried with the same request ID. A repeat gets the stored
  reply and is not executed again.
- **Scaling revision** is a hash of its content. Data scaled with other settings is
  never accepted.
- **Timeouts:** measurement older than 350 ms or no poll for 500 ms trips a running
  start; 500 ms without a poll opens the contactor permissive.
