# Hardware as read from the schematics

Source: seven photographed sheets. Net labels sit directly above their wire; this was
checked against pins with a fixed function (SWDIO on PA13, TX on PA9).

## Findings that need a decision

| # | Finding | Effect | What the firmware does |
|---|---|---|---|
| 1 | The driver board has **three** gate signals (`Dri_signal_A/B/C`), one per antiparallel SCR pair, not six. | HW-01/CTL-02 ask for six controlled paths. | Six firing events per cycle on three lines. The forward-biased SCR turns on. Safe because the initial angle is limited to 120° and each window closes before the opposite SCR is due. Each window lasts until at least 105°, and at 30° or less the gates stay on without a gap, so that the lagging current of an unloaded motor is always taken over by the opposite SCR. |
| 2 | Gate drive (sheet received 2026-12-25): two inverters, then the LEDs of three MOC3052 optotriacs in series from +5 V. | CPU pin **low** = SCR on. | `BOARD_GATE_ACTIVE_HIGH 0`, steady level without pulse train. |
| 3 | CT/PT signals pass a bridge rectifier and 1 kΩ ∥ 10 µF. The ADC sees an average, not the waveform. | MEA-02 (RMS of chopped current) cannot be met by plain sampling. | Reconstructs the waveform from `v + RC·dv/dt`. In simulation the error is ≤1.1 % with exactly 10 ms RC, but +14 %/−10 % if the capacitor is 20 % low/high. **Recommended: Cp8–Cp15 = 10 nF and at the same time R100, R102, R106 = 470 Ω**, then 滤波常数 0 and 互感变比 255.3. With 10 nF and the old 1 kΩ the current range ends at 396 A peak and a start trips with E14. |
| 4 | Main CPU and driver CPU transmit on the same net `LCD_TX`; both listen on `LCD_RX`. There is no direct measurement-to-control link. | Protection data can only pass through the HMI. | HMI is bus master; slaves release TX except when answering. If the relayed data stops, the control MCU trips. |
| 5 | Connector pin 2 is `LCD_TX` on the main board and `TX` on the display board; pin 3 is RX on both. | A straight cable connects TX to TX. | None possible in software: **the cable must cross pins 2 and 3.** |
| 6 | The labels cut off on the Main CPU sheet were supplied by the hardware owner on 2026-12-25, except `DI_2` and `DI_3`. | None: these two have no function. | `DI_2` and `DI_3` are marked UNVERIFIED in `measure/target/board_meas.h`. |
| 7 | `Sig_x` optocouplers get at most about 1.4 mA (311 V / 220 kΩ) but must sink about 1 mA through 3 kΩ. | Marginal; may never read low with a weak optocoupler. | Start is refused if no blocking voltage is seen. If this happens on good hardware, raise R62/R77/R92 to about 10 kΩ rather than disabling 管压检测. |
| 8 | Three heatsink switches in parallel to GND. | Works only with normally-open switches; a broken wire is not detected. | Low = too hot. |
| 9 | Synchronisation is measured phase to N. | The neutral must be connected. | No sync, no firing. |
| 10 | Gate pins float during reset. | The pull-ups R55, R70, R85 hold the SCRs off. | Driven high (off) as the first action. |
| 11 | The LED of the heatsink optocoupler (Input-output sheet) appears to have its anode at `PI_Heat`, while the switches connect `PI_Heat` to GND. | If the board is built like this, overheating is never detected. | None possible in software. **Test it: `GUIDE.md`, stage 4, test 6.** R47 (4.7 kΩ) also gives only about 0.8 mA; use 680 Ω. |
| 12 | PT1–PT3 return to `N2`, the terminals are labelled `N`. | Without a link, `N2` is an artificial neutral and correct only for equal phase voltages. | Measure `N2` against `N`. |
| 13 | 10 kΩ and C17 (C21, C25; value not printed) switch the gates off late, D12 (D16, D20) switches them on fast. | Simulated: 1 ms delay at 130° to 140° gives full voltage at once. | Initial angle limited to 120°. **Measure the delay**, target below 0.5 ms (`GUIDE.md`, stage 6b). |
| 14 | U19 is only labelled 7404. Its second inverter is driven through 10 kΩ. | A TTL type (74LS04, 7404) may not be pulled low: gates always on. | None possible in software. **Must be 74HCT04 or 74HC04.** |
| 15 | The three LEDs leave about 1.5 V for 100 Ω: roughly 10 mA, less with unfavourable parts. | Close to the trigger current of the MOC3052. | None. Measure the voltage across R59, R74, R89. |
| 16 | R61, R76, R91 are only 150 Ω. | The peak current through the optotriac can reach about 3 A when firing near the voltage peak. | None. The data sheet allows 1 A: use 510 Ω. |
| 17 | R20, R24, R28, R32, R40 (10 kΩ) give the input optocouplers only about 1.1 mA, just what the output side needs. | An input may not be recognised with a weak optocoupler. | None. Use 2.2 kΩ. |

All weaknesses, with the parts and pins to change: `IMPROVEMENTS.md`. The pins PB13 and PE15 of the Driver CPU and
PB12 and PC4 of the Main CPU are reserved for the proposed circuits.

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
