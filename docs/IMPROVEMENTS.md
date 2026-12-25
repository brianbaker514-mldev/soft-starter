# Weaknesses of the present circuit, and how to improve it

This applies **even if every test in `GUIDE.md` passes**. The tests prove that the device works while all
parts are healthy. They do not prove that it stays safe when a part fails.

- Values here are **calculated**, except where "simulated" is written. Nothing was measured on hardware.
- Check every value against the data sheet of the part you buy.
- Net and part names are those of `hardware/FSD_schematics.pdf`. "Free pin" means free **in the drawing**: check the board.
- Power circuit, fuses and emergency stop must be checked by a qualified person.

# Part 1 – Weaknesses

## A. Can cause danger or destroy the power part

| # | Weakness | What can happen after a successful test |
|---|---|---|
| A1 | **Nothing can block the gates except the CPU pin.** The optotriac LEDs are always connected to +5 V. | U19 fails, a pin sticks low, or 3.3 V comes up later than 5 V at power-on: the SCRs fire without START. |
| A2 | **No hardware overcurrent trip.** Current goes Main CPU → display bus → Driver CPU. | If a program hangs or the display cable breaks, the gates react late: 352 ms for loss of data (simulated). |
| A3 | **A welded contactor is not detected.** No feedback contact is read. | A shorted SCR and a welded contactor together: the motor cannot be stopped. |
| A4 | **SCRs do not isolate.** The snubber and the 3 × 1 MΩ always conduct. | Motor terminals can give a shock while the motor stands still. |
| A5 | **No semiconductor fuses and no varistors are drawn.** | A short circuit destroys the SCR modules. A mains surge can turn an SCR on or break it down. |
| A6 | **Heatsink detection probably does not work.** The LED of U15 is drawn reversed, a broken wire looks "cool", and R47 gives only 0.8 mA where about 1.1 mA is needed. | The SCRs overheat without any warning. |

## B. Works on one board, may fail on the next one or when hot

| # | Weakness | What can happen |
|---|---|---|
| B1 | Three LEDs in series from +5 V leave about 1.5 V for 100 Ω: about 10 mA. The MOC3052 may need up to 10 mA. | One phase sometimes does not fire: unbalance, vibration. |
| B2 | C17, C21, C25 with 10 kΩ switch the gates off late. | Simulated: with 1 ms delay, an angle of 130° to 140° gives full voltage at once. The firmware limit of 120° avoids this. |
| B3 | U19 may be a TTL type. Its second input is pulled low only through 10 kΩ. | The gate may stay on. |
| B4 | R61, R76, R91 are 150 Ω: up to 490 V / 150 Ω = 3.3 A. The MOC3052 rating is 1 A. | The optotriacs age and fail, possibly shorted. |
| B5 | Snubber resistors R53, R68, R83 (2 W) carry up to about 2.4 to 2.9 W during a ramp. | They overheat with frequent starts, then the snubber is missing. |
| B6 | Cp11, Cp12, Cp15 (10 µF) smooth the current signal. | 20 % capacitor error gives 10 to 14 % current error (simulated). |
| B7 | No clamp at the ADC pins. | A short-circuit current can exceed the pin limit and damage the CPU. |
| B8 | Digital inputs: 10 kΩ gives only about 1.1 mA, just what the output side needs. | An input is not recognised with a weak or old optocoupler. |
| B9 | Sig_x: at most 1.4 mA through 220 kΩ, with a 3 kΩ pull-up. | False "SCR or motor" message. One 220 kΩ resistor also carries the full 490 V peak. |

## C. Interference and equipment protection

| # | Weakness | What can happen |
|---|---|---|
| C1 | 12 V input: no fuse, no surge protection, no reset supervisor. | CPU damage or random restarts. |
| C2 | Display cable without filter or ESD protection. | Bus errors and unwanted stops. |
| C3 | RS-485 is not isolated, and transmits when its direction pin is open. | Ground currents damage the CPU; the bus is blocked during reset. |
| C4 | AI+: 20 mA × 250 Ω = 5 V. LM358 (U50A) runs from 5 V. | The 3.3 V ADC pin can get too much voltage. |
| C5 | N2 is not visibly connected to N. | Wrong phase voltages with an unequal supply. |
| C6 | No earth-fault detection and no motor temperature input. | Both faults are found late or never. |
| C7 | SCRs carry the current all the time: about 186 W of heat at the assumed data. | Large heatsink, dependence on the fan. |

# Part 2 – What to change first

These changes fit on the **present board**:

| Order | Remove | Fit | Solves | Firmware or setting |
|---|---|---|---|---|
| 1 | – | Emergency stop and feedback in the contactor circuit (3.3) | A3, A4 | contactor feedback: new |
| 2 | – | Semiconductor fuses and varistors in the cabinet (3.4) | A5 | none |
| 3 | U19 if it is not CMOS | **74HCT04** | B3 | none |
| 4 | C17, C21, C25 | **10 nF** X7R, 50 V | B2: delay about 0.12 ms | none. Keep the 120° limit |
| 5 | R47 4.7 kΩ | **680 Ω**, and turn the LED of U15 round (3.5) | A6 | `TEMP_HOT_LEVEL 1` |
| 6 | R61, R76, R91 150 Ω | **510 Ω / 3 W**, pulse-proof | B4 | none |
| 7 | R53, R68, R83 100 Ω / 2 W | **100 Ω / 5 W**, pulse-proof, low inductance | B5 | none |
| 8 | R100, R102, R106 1 kΩ **and** Cp11, Cp12, Cp15 10 µF | **470 Ω 1 %** and **10 nF** | B6 | 互感变比 255.3, 滤波常数 0 |
| 9 | Cp8, Cp9, Cp10, Cp13, Cp14 10 µF | **10 nF** (their 1 kΩ stays) | B6 | done together with 8 |
| 10 | R20, R24, R28, R32, R40 10 kΩ | **2.2 kΩ** 0.25 W | B8: 4.9 mA | none |
| 11 | R62, R77, R92 3 kΩ | **10 kΩ** | B9 | none |

**Do 8 and 9 together, never one alone.** There is only one filter setting for all channels. With 10 nF but still
1 kΩ in the current channels, the range ends at 396 A peak and the simulated start stopped with E14. With
470 Ω the simulated start finished (error −0.13 % in running, −2.6 % during the ramp).

A1, A2 and B1 need extra parts. They can be built on a small add-on board, or in the next board revision.

# Part 3 – Every change in detail

## 3.1 Independent gate enable (A1) – most important new circuit

**Purpose:** the LEDs get supply only while the Driver CPU is alive *and* the safety contact is closed.
The CPU must produce a 1 kHz square wave. A pin stuck high or low gives no supply.

**Remove:** the direct +5 V connection at U16 pin 1, U22 pin 1, U27 pin 1 and at C15, C19, C23.
Together they become a new net `GATE_V`.

**Add:**

| Part | From | To |
|---|---|---|
| Ca 100 nF | Driver CPU U32 **PB13 (pin 52)** | BAT54S pin 3 |
| BAT54S | pin 1 | GND |
| Cb 470 nF, parallel Ra 100 kΩ | BAT54S pin 2 | GND |
| Rb 47 kΩ | BAT54S pin 2 | base of Qa (S8050) |
| Qa S8050 | collector | gate of Qb. Emitter to GND |
| Rc 10 kΩ | gate of Qb | source of Qb |
| Qb AO3401A (P-MOSFET) | source: +5 V **through a contact of the emergency-stop relay** | drain: `GATE_V` |
| Rd 4.7 kΩ | `GATE_V` | GND (discharges the net) |

```
PB13 --||--+--|>|--+--[47k]--B  Qa          +5V --/ E-stop /--S  Qb  D-- GATE_V --> U16.1 U22.1 U27.1
     100nF |       |          C----[gate of Qb]                                 \--[4.7k]-- GND
          _|_     === 470nF   E                     10k from gate to source
          /_\      |  || 100k |
           |       |          |
          GND     GND        GND        (BAT54S = the two diodes)
```

**Result:** `GATE_V` disappears within about 50 ms after the CPU stops. This is a backup: the normal stop stays fast.
**Firmware (new):** toggle PB13 only while firing is allowed and the program runs correctly.
**Test:** hold the Driver CPU in reset, and separately open the E-stop contact. `GATE_V` must be 0 V both times.

## 3.2 Stronger and faster gate drive (B1, B2, B3) – next revision

**Remove (phase A / B / C):** the second inverter of U19 (pins 3-4 / 9-8 / 13-12), R58 / R73 / R88 (10 kΩ), D12 / D16 / D20, C17 / C21 / C25, R59 / R74 / R89 (100 Ω).

**Add for each phase:**

| Part | From | To |
|---|---|---|
| 2.2 kΩ | U19 **pin 2** (B: pin 6, C: pin 10) | base of an S8050 |
| 10 kΩ | base | GND |
| S8050 | emitter | GND |
| 510 Ω, 0.25 W | collector | cathode of the last LED: **U18 pin 2** (B: **U24 pin 2**, C: **U29 pin 2**) |

Connect the unused inputs of U19 (pins 3, 9, 13) to GND.

Feed `GATE_V` from **+12 V** instead of +5 V. In circuit 3.1 then connect the collector of Qa to the gate of Qb
**through 10 kΩ**: with Rc 10 kΩ the gate-source voltage stays at −6 V (the limit of the AO3401A is ±12 V).
Rd becomes 10 kΩ.

**Result:** (12 V − 3 × 1.2 V − 0.2 V) / 510 Ω = **16 mA** instead of about 10 mA, and practically no switch-off delay.
**Unchanged:** CPU pin low = SCR on, so `BOARD_GATE_ACTIVE_HIGH` stays 0.
**Do not** simply use +12 V with the old circuit: U19 is a 5 V part.
**Test:** 8 V across each 510 Ω while its phase fires, 0 V at rest.

## 3.3 Contactor, emergency stop, feedback (A3, A4)

| Add | Connect | Purpose |
|---|---|---|
| Emergency-stop safety relay, two contacts | contact 1 **in series** with K12–K14 and the contactor coil; contact 2 in the supply of 3.1 | the motor stops without any CPU |
| Auxiliary contact of the contactor (normally open) | between **P3 pin 6 (+12 V)** and **P3 pin 2 (P_IN2 → DI_2)** | welded contactor is recognised |
| 100 Ω / 2 W + 0.1 µF class X2, in series | directly across the AC contactor coil | protects relay contact, less interference |
| Lockable main switch in front of the device | L1, L2, L3 | isolation for work on the motor |

**Firmware (new):** DO1 off, but DI_2 still on after 0.2 s → fault, no start. DO1 on, but DI_2 not on after 0.5 s → fault.
First confirm that DI_2 really is PC6 (pin 63).
**If the contactor is welded, no low-voltage circuit can open it.** For this case use a second contactor in series or
a main breaker with shunt trip, operated by the feedback fault.

## 3.4 Fuses and overvoltage (A5)

| Add | Where | How to choose |
|---|---|---|
| 3 semiconductor fuses, class aR | L1, L2, L3 before the SCRs | I²t **below** the I²t of the SCR module; the curve must carry the start current (about 350 A in the simulation) for the whole ramp. Choose after the full SCR type is known |
| Line fuses or breaker, class gG | in front of these | protects the cable: an aR fuse does not |
| 3 varistors **S20K510** | L1–L2, L2–L3, L3–L1, behind the fuses, short wires | 510 V AC, about 1355 V at 100 A |
| Surge protector type 2 | supply of the cabinet, with PE | larger surges |

The SCRs should be **1600 V** types. The voltage class of the MTC300A is still unknown: with 1200 V SCRs these
varistors do not protect enough.

## 3.5 Heatsink temperature (A6)

**Step 1, present board:**

1. Use three normally **closed** thermostats (for example 80 °C), wired in series outside the board. Connect the two ends to **J1**; leave J2 and J3 empty.
2. Exchange the connections of **U15 pins 1 and 2**, so that the current flows: +5 V → R47 → U15 pin 1 → U15 pin 2 → J1 → thermostats → GND.
3. **R47: 4.7 kΩ → 680 Ω**, giving 5.6 mA.
4. Set `TEMP_HOT_LEVEL` to `1` in `measure/target/board_meas.h`.

**Result:** too hot, broken wire and missing plug all report "too hot". The old normally open switches must not be used with this.

**Step 2, next revision, real temperature:** NTC 10 kΩ (B = 3950) from Main CPU U1 **PC4 (pin 33)** to GND, 10 kΩ 1 % from
PC4 to 3.3 V, 100 nF from PC4 to GND. About 0.43 V at 75 °C and 0.33 V at 85 °C. Near 3.3 V = wire broken,
near 0 V = short circuit. **Check PC4 first:** the CPU pin of `AI_Input` was cut off in the photo and could be this one. If it is, use PB1 (pin 36, ADC channel 9). Mount it electrically insulated. **Firmware (new):** ADC channel 14, warning and trip limits.

## 3.6 Current measurement and hardware trip (A2, B6, B7)

**Measuring part** (phase A / B / C):

| Change | Value | Purpose |
|---|---|---|
| R100, R102, R106 | 1 kΩ → **470 Ω 1 %** | range 396 A → 842 A peak |
| Cp11, Cp12, Cp15 | 10 µF → **10 nF** | true waveform, no capacitor error |
| add 1 kΩ in series to U1 **PC0, PC1, PC2 (pins 15, 16, 17)** | 1 kΩ | limits the pin current |
| add BAT54S at each of these pins | pin 1 to GND, pin 2 to 3.3 V, pin 3 to the ADC pin | clamps the voltage |
| add shorting terminals for the CT wires | – | **an open CT secondary makes dangerous voltage**: short it before unplugging |

**Trip part**, one LM339 (supply +5 V, pin 3; GND, pin 12; 100 nF between them):

| Part | From | To |
|---|---|---|
| 3.3 kΩ and 10 kΩ divider, 10 nF | 3.3 V → 3.3 kΩ → `I_LIM` → 10 kΩ → GND | `I_LIM` = 2.48 V = about **640 A peak** |
| three comparators | `I_LIM` to each **+** input | – |
| 1 kΩ, then 1 nF to GND, for each phase | `AI_IA`, `AI_IB`, `AI_IC` (before the 1 kΩ to the ADC) | each **−** input |
| three open-collector outputs | joined | net `TRIP_N` |
| 1 kΩ | Main CPU U1 **PB12 (pin 51)** | `TRIP_N` |
| 10 kΩ | `TRIP_N` | GND |
| direct wire | `TRIP_N` | Driver CPU U32 **PE15 (pin 46)** = TIM1_BKIN |

Unused fourth comparator: + input to GND, − input to `I_LIM`, output open.

**How it works:** PB12 high = "measurement healthy". Overcurrent, a hanging Main CPU after its watchdog reset, or a broken wire pulls
`TRIP_N` low. Timer TIM1 then switches all three gates off **in hardware**, within microseconds, without the display bus.
An SCR that already conducts continues until its current reaches zero (up to about one mains period), so the fuses are still needed.

**Firmware (new):** Main CPU drives PB12 high only while healthy. Driver CPU: PE15 as input, TIM1 break enabled,
active low, automatic restart disabled, shown as a fault. The gates already use TIM1, so the pins stay.
**Test, motor off:** apply 2.6 V to `AI_IA` with the CT disconnected. PE14, PE12, PE10 must be high at once and stay high.

## 3.7 Optotriac, snubber and Sig_x (B4, B5, B9)

| Part | Change | Reason |
|---|---|---|
| R61, R76, R91 | 150 Ω / 2-3 W → **510 Ω / 3 W** pulse-proof | 490 V / 510 Ω = 0.96 A, below 1 A |
| R53, R68, R83 | 100 Ω / 2 W → **100 Ω / 5 W** pulse-proof | power reserve |
| C16, C20, C24 | keep 0.1 µF / 1.6 kV, but use a polypropylene pulse type | the pulse is about 5 A |
| 220 kΩ / 2 W in front of each Sig_x optocoupler | **2 × 110 kΩ / 1 W in series** | halves the voltage on each resistor |
| R62, R77, R92 | 3 kΩ → **10 kΩ** | only 0.33 mA needed instead of 1 mA |

After changing to 510 Ω, check with little motor load that every SCR still fires: the gate current is smaller at low
voltage. If one does not fire, the gate current needed by that module is too high for this circuit. Do not go below
510 Ω; use gate pulse transformers instead.

## 3.8 Digital inputs (B8)

R20, R24, R28, R32, R40: 10 kΩ → **2.2 kΩ**. For long wires add **100 nF** from DI_1 to DI_5 (CPU side) to GND.

## 3.9 Supply and reset (C1)

| Add | Where | Purpose |
|---|---|---|
| fuse 1 A slow, or suitable PTC | before D_Power1 | short circuit |
| **SMBJ15A** | behind D_Power1, +12 V to GND | surge |
| **SMBJ5.0A** | +5 V to GND | surge |
| 470 µF / 25 V low ESR | +12 V to GND | short supply dips |
| 2.93 V supervisor, open drain (for example TLV803S) | supply of each CPU → its **NRST (pin 14)** | clean reset at low voltage |
| 100 nF at each VDD pin, if missing | U1, U32, display CPU | interference |

## 3.10 Display cable, RS-485, AI+ (C2, C3, C4)

- **Display cable:** shielded, below 2 m, away from motor cables. **100 Ω** in series in TX and RX at both ends, ESD diodes (for example PESD5V0S1BA) from each line to GND at both connectors. Pins 2 and 3 stay crossed.
- **RS-485 direction, U4:** remove R7 from +5 V. Connect the collector of U4 to +5 V, its emitter to MAX485 pins 2 and 3, and R7 (4.7 kΩ) from there to GND. The bus then stays free during reset. **Firmware:** `485_DIR` is reversed: high = receive.
- **RS-485 bus:** **120 Ω** with a jumper between A and B, **SM712** from A and B to bus ground. For a long cable: isolated supply (for example B0505S) for the MAX485, with its ground separated from the CPU ground.
- **AI+:** R131 250 Ω → **150 Ω 1 %** (20 mA = 3.0 V), 1 kΩ in series and a BAT54S (GND / 3.3 V) at the ADC pin.

## 3.11 Extra functions (C5, C6, C7)

| Function | Add | Connect | Firmware |
|---|---|---|---|
| Correct phase voltage | wire link | N2 to N, after checking the transformers | none |
| Earth fault | earth-leakage relay with one ring transformer around L1, L2, L3 **together** | its healthy contact in series with the interlock at DI_1 | none (shows E16) |
| Motor too hot | PTC thermistor relay in the motor winding circuit | healthy contact also in the DI_1 series | none (shows E16) |
| Bypass | contactor parallel to the SCRs, rated for motor current | coil through an auxiliary relay on DO2, feedback contact to DI_3 | **new. DO2 is not a bypass command today** |
| Fan monitoring | fan with alarm contact | DI_4 | new |

With a bypass the snubbers and gate circuits must remain connected, and the bypass must open **before** a soft stop begins.
The CTs must stay in the motor current path.

# Part 4 – Order of work

1. **Before regular use with mains:** 3.3, 3.4, 3.5 step 1, and lines 3 to 7 of the table in Part 2.
2. **Before unattended use:** 3.1 and 3.6 with new firmware.
3. **Next board revision:** 3.2, 3.7 to 3.10 together, with the creepage distances between mains and low voltage checked.
4. **Options:** 3.11.

After every hardware change repeat stages 4, 5 and 6 of `GUIDE.md` **without the motor**. Changes marked "new" are **not**
in the present firmware: the circuit alone has no effect, or (3.1 and 3.6) keeps the gates off.
