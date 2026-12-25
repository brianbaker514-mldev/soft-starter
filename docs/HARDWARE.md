# Hardware as read from the schematics

Source: six photographed sheets. Net labels sit directly above their wire; this was
checked against pins with a fixed function (SWDIO on PA13, TX on PA9).

## Findings that need a decision

| # | Finding | Effect | What the firmware does |
|---|---|---|---|
| 1 | The driver board has **three** gate signals (`Ctr_signal_A/B/C`), one per antiparallel SCR pair, not six. | HW-01/CTL-02 ask for six controlled paths. | Six firing events per cycle on three lines. The forward-biased SCR turns on. Safe because the initial angle is limited to 140° and each window closes before the opposite SCR is due. Each window lasts until at least 105°, and at 30° or less the gates stay on without a gap, so that the lagging current of an unloaded motor is always taken over by the opposite SCR. |
| 2 | `driver_circuit.SchDoc` (gate drive) was not photographed. | Gate polarity, pulse-transformer or opto drive, pulse current unknown. | Settings in `control/target/board_ctrl.h`, all marked UNVERIFIED. |
| 3 | CT/PT signals pass a bridge rectifier and 1 kΩ ∥ 10 µF. The ADC sees an average, not the waveform. | MEA-02 (RMS of chopped current) cannot be met by plain sampling. | Reconstructs the waveform from `v + RC·dv/dt`. In simulation the error is ≤1.1 % with exactly 10 ms RC, but +14 %/−10 % if the capacitor is 20 % low/high. **Recommended: replace Cp8–Cp15 with about 10 nF** and set parameter 滤波常数 to 0. |
| 4 | Main CPU and driver CPU transmit on the same net `LCD_TX`; both listen on `LCD_RX`. There is no direct measurement-to-control link. | Protection data can only pass through the HMI. | HMI is bus master; slaves release TX except when answering. If the relayed data stops, the control MCU trips. |
| 5 | Connector pin 2 is `LCD_TX` on the main board and `TX` on the display board; pin 3 is RX on both. | A straight cable connects TX to TX. | None possible in software: **the cable must cross pins 2 and 3.** |
| 6 | The labels cut off on the Main CPU sheet were supplied by the hardware owner on 2026-12-25, except `DI_2` and `DI_3`. | None: these two have no function. | `DI_2` and `DI_3` are marked UNVERIFIED in `measure/target/board_meas.h`. |
| 7 | `Sig_x` optocouplers get at most about 1.4 mA (311 V / 220 kΩ) but must sink about 1 mA through 3 kΩ. | Marginal; may never read low with a weak optocoupler. | Start is refused if no blocking voltage is seen. If this happens on good hardware, raise R62/R77/R92 to about 10 kΩ rather than disabling 管压检测. |
| 8 | Three heatsink switches in parallel to GND. | Works only with normally-open switches; a broken wire is not detected. | Low = too hot. |
| 9 | Synchronisation is measured phase to N. | The neutral must be connected. | No sync, no firing. |
| 10 | Gate pins float during reset. | Undefined gate level for some milliseconds at power-up. | Driven inactive as the first action. Check for external resistors that hold the drive off. |
| 11 | The LED of the heatsink optocoupler (Input-output sheet) appears to have its anode at `PI_Heat`, while the switches connect `PI_Heat` to GND. | If the board is built like this, overheating is never detected. | None possible in software. **Test it: `GUIDE.md`, stage 4, test 6.** |
| 12 | PT1–PT3 return to `N2`, the terminals are labelled `N`. | Without a link, `N2` is an artificial neutral and correct only for equal phase voltages. | Measure `N2` against `N`. |

RS-485/Modbus, the AT24C08 EEPROMs and AI+ are fitted but unused: remote control is
optional in the specification. The main CPU holds `485_DIR` low, because the RS-485 chip
would transmit all the time with that pin open.

## Pin map

**Control ("Driver", U32)** – PB11/PA2/PA4 Sync A/B/C · PB10/PA1/PA3 Sig A/B/C ·
PE14/PE12/PE10 gate A/B/C (TIM1 CH4/CH3N/CH2N) · PA9/PA10 bus · PB12 LED

**Measurement ("Main CPU")** – PC0/PC1/PC2 current A/B/C · PC3 `AI_UC` ·
PA1 `AI_UA` · PA0 `AI_UB` · PB0 `AI_AB` · PA2 `AI_BC` · PD15 DI1 interlock · PC6, PC8 DI2,
DI3 (unverified) · PA11, PA12 DI4, DI5 · PD8 heatsink switch · PA8 `485_DIR` · PA9/PA10
`485_TX`/`485_RX` · PB6/PB7 I²C SCL/SDA ·
PD0/PD2/PD4 DO1–DO3 · PD10 fan · PC10/PC11 bus · PE2 LED

**HMI ("Display")** – PD0–PD7 LCD D7–D0 (reversed) · PB5 E, PB6 R/W, PB7 RS ·
PC11 CS1, PC10 CS2 · PE15 YES (确认), PE11 UP, PA5 DOWN, PE13 START, PE9 STOP,
PA7 SET (返回) · PA9/PA10 bus · PC6 LED

## Relay functions (chosen here, please confirm)

| Output | Function |
|---|---|
| DO1 | Main contactor permissive. Energised only while healthy; drops on any fault, bus loss, reset or power loss. Pulse suppression cannot stop a shorted SCR, so wire this to a contactor. |
| DO2 | "Start complete" signal. **Not a bypass command**: there is no bypass feedback input. |
| DO3 | Fault |
| Fan | On while active and 2 minutes afterwards |
