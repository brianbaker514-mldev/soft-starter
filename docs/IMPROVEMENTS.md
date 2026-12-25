# Weaknesses of the present circuit, and how to improve it

This applies **even if every test in `GUIDE.md` passes**. The tests prove that the device works while all
parts are healthy. They do not prove that it stays safe when a part fails.

- Values here are **calculated**, except where "simulated" is written. Nothing was measured on hardware.
- Check every value against the data sheet of the part you buy.
- Net and part names are those of `hardware/FSD_schematics.pdf`. "Free pin" means free **in the drawing**: check the board.
- **Drawings:** `hardware/FSD_schematics.pdf` pages 8 and 9 show the new circuits (Altium: `hardware/altium/FSD_Proposed.PrjPcb`).
  On the sheets of the present board a purple `PROPOSED` value stands next to every part to be changed.
- **Program:** the code for the new circuits is already in the project, switched off with `//`. How to use it: Part 5.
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
| 1 | – | Emergency stop and feedback in the contactor circuit (3.3) | A3, A4 | code PROPOSED 3 |
| 2 | – | Semiconductor fuses and varistors in the cabinet (3.4) | A5 | none |
| 3 | U19 if it is not CMOS | **74HCT04** | B3 | none |
| 4 | C17, C21, C25 | **10 nF** X7R, 50 V | B2: delay about 0.12 ms | none. Keep the 120° limit |
| 5 | R47 4.7 kΩ | **680 Ω**, and turn the LED of U15 round (3.5) | A6 | code PROPOSED 4 |
| 6 | R61, R76, R91 150 Ω | **510 Ω / 3 W**, pulse-proof | B4 | none |
| 7 | R53, R68, R83 100 Ω / 2 W | **100 Ω / 5 W**, pulse-proof, low inductance | B5 | none |
| 8 | R100, R102, R106 1 kΩ **and** Cp11, Cp12, Cp15 10 µF | **470 Ω 1 %** and **10 nF** | B6 | code PROPOSED 5, or in the menu 互感变比 255.3, 滤波常数 0 |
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
The CPU must produce a square wave (500 Hz). A pin stuck high or low gives no supply.

**Remove:** the direct +5 V connection at U16 pin 1, U22 pin 1, U27 pin 1 and at C15, C19, C23.
Together they become a new net `GATE_V`.

**Add:**

| Part | From | To |
|---|---|---|
| C901 220 nF | Driver CPU U32 **PB13 (pin 52)** | BAT54S pin 3 |
| D901 BAT54S | pin 1 | GND |
| C902 470 nF, parallel R901 100 kΩ | BAT54S pin 2 | GND |
| R902 47 kΩ | BAT54S pin 2 | base of Q901 (S8050) |
| R903 10 kΩ | collector of Q901. Emitter to GND | gate of Q902 |
| R904 10 kΩ | gate of Q902 | source of Q902 |
| Q902 AO3401A (P-MOSFET) | source: +5 V **through a contact of the emergency-stop relay** | drain: `GATE_V` |
| R905 4.7 kΩ | `GATE_V` | GND (discharges the net) |

```
PB13 --||--+--|>|--+--[47k]--B Q901               +5V --/ E-stop /--S Q902 D-- GATE_V --> U16.1 U22.1 U27.1
     220nF |       |          C----[10k]---[gate Q902]                       \--[4.7k]-- GND
          _|_     === 470nF   E                     10k from gate to source
          /_\      |  || 100k |
           |       |          |
          GND     GND        GND        (BAT54S = the two diodes)
```

**Result:** `GATE_V` disappears about 20 to 50 ms after the CPU stops (simple calculation: 18 to 24 ms). This is a backup: the normal stop stays fast.
**Firmware:** PROPOSED 1. PB13 changes only while firing is requested and the main program runs.
**Test:** hold the Driver CPU in reset, and separately open the E-stop contact. `GATE_V` must be 0 V both times. Without a start request it is always 0 V, so the voltages
in stage 5 of `GUIDE.md` (U19 pins high) then only show the state of U19.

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

Feed `GATE_V` from **+12 V** instead of +5 V. Circuit 3.1 needs no other change: R903 and R904 keep the gate-source voltage at −6 V (the limit of the AO3401A is ±12 V).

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

**Firmware:** PROPOSED 3. DO1 off, but DI_2 still on after 0.2 s = welded: E19 接触器故障, DO1 stays off until the power is
switched off. DO1 on, but DI_2 not on after 0.5 s = not closed: E19, also while the emergency stop is pressed.
First confirm that DI_2 really is PC6 (pin 63).
**If the contactor is welded, no low-voltage circuit can open it.** For this case use a **second
contactor in series**, both coils in parallel, both auxiliary contacts in parallel.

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
4. Remove the `//` of PROPOSED 4 in `measure/target/board_meas.h`.

**Result:** too hot, broken wire and missing plug all report "too hot". The old normally open switches must not be used with this.

**Step 2, next revision, real temperature:** NTC 10 kΩ (B = 3950) from Main CPU U1 **PC4 (pin 33)** to GND, 10 kΩ 1 % from
PC4 to 3.3 V, 100 nF from PC4 to GND. About 0.43 V at 75 °C and 0.33 V at 85 °C. Near 3.3 V = wire broken,
near 0 V = short circuit. **Check PC4 first:** the CPU pin of `AI_Input` was cut off in the photo and could be this one. If it is, use PB1 (pin 36, ADC channel 9). Mount it electrically insulated. **Firmware:** PROPOSED 6: trip at 85 °C, ready again below 75 °C. A broken sensor also trips. With PB1 change `GPIOC, 4` to
`GPIOB, 1`, channel 14 to 9, and the sampling time register (`SMPR2 = 7uL << 27`).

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

**Firmware:** PROPOSED 2, in **both** programs. Main CPU: PB12 is high only while the measurement works and no overcurrent is stored.
Driver CPU: PE15 is the break input of TIM1, active low, no automatic restart. The display shows E20 硬件保护动作.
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
- **RS-485 direction, U4:** remove R7 from +5 V. Connect the collector of U4 to +5 V, its emitter to MAX485 pins 2 and 3, and R7 (4.7 kΩ) from there to GND. The bus then stays free during reset. **Firmware:** PROPOSED 7, because `485_DIR` is reversed: high = receive.
- **RS-485 bus:** **120 Ω** with a jumper between A and B, **SM712** from A and B to bus ground. For a long cable: isolated supply (for example B0505S) for the MAX485, with its ground separated from the CPU ground.
- **AI+:** R131 250 Ω → **150 Ω 1 %** (20 mA = 3.0 V), 1 kΩ in series and a BAT54S (GND / 3.3 V) at the ADC pin.

## 3.11 Extra functions (C5, C6, C7)

| Function | Add | Connect | Firmware |
|---|---|---|---|
| Correct phase voltage | wire link | N2 to N, after checking the transformers | none |
| Earth fault | earth-leakage relay with one ring transformer around L1, L2, L3 **together** | its healthy contact in series with the interlock at DI_1 | none (shows E16) |
| Motor too hot | PTC thermistor relay in the motor winding circuit | healthy contact also in the DI_1 series | none (shows E16) |
| Bypass | contactor parallel to the SCRs, rated for motor current | coil through an auxiliary relay on DO2, feedback contact to DI_3 | **not written, not drawn. DO2 is not a bypass command today** |
| Fan monitoring | fan with alarm contact | DI_4 (P3 pin 4), +12 V from P3 pin 6 | PROPOSED 8 |

With a bypass the snubbers and gate circuits must remain connected, and the bypass must open **before** a soft stop begins.
The CTs must stay in the motor current path.

# Part 4 – Order of work

1. **Before regular use with mains:** 3.3, 3.4, 3.5 step 1, and lines 3 to 7 of the table in Part 2.
2. **Before unattended use:** 3.1 and 3.6 with PROPOSED 1, 2 and 5.
3. **Next board revision:** 3.2, 3.7 to 3.10 together, with the creepage distances between mains and low voltage checked.
4. **Options:** 3.11.

After every hardware change repeat stages 4, 5 and 6 of `GUIDE.md` **without the motor**.

# Part 5 – Switching on the code

The lines stand between `>>> PROPOSED n` and `<<< PROPOSED n`. Each starts with `//`, so the present program ignores them.

1. Build and check the circuit first.
2. In Keil press Ctrl+Shift+F and search for `PROPOSED n` (n = the number).
3. In **every** block found with this number remove the `//` at the start of the lines (select them, then Edit → Advanced → Uncomment Selection). Leave the `/* */` lines.
4. Build. Program every CPU named in the table.
5. Test without the motor.

| n | Function | File | Blocks | Program again | If you switch it on **without** the circuit |
|---|---|---|---|---|---|
| 1 | Gate enable | `control/target/main.c` | 2 | Driver CPU | nothing: a free pin changes its level |
| 2 | Hardware trip | `control/target/main.c` | 5 | Driver CPU | no start, 硬件保护动作 |
| 2 | | `measure/target/main.c` | 2 | Main CPU | nothing |
| 3 | Contactor feedback | `measure/target/main.c` | 1 | Main CPU | no start, 接触器故障 |
| 4 | Closed thermostats | `measure/target/board_meas.h` | 1 | Main CPU | no start, 散热器过热 |
| 5 | 470 Ω and 10 nF | `common/fsd_params.c` | 1 | Driver CPU | **current is shown more than twice too high** |
| 6 | Temperature sensor | `measure/target/main.c` | 3 | Main CPU | no start, 散热器过热 |
| 7 | RS-485 direction | `measure/target/main.c` | 1 | Main CPU | RS-485 chip transmits all the time |
| 8 | Fan alarm | `measure/target/main.c` | 1 | Main CPU | 散热器过热 5 s after the fan starts |

- The other direction is worse: **with the parts of number 5 but the old settings the current is shown too low.** Change both together. A device that already has stored settings keeps them: enter 互感变比 255.3 and 滤波常数 0 in the menu.
- The new messages E19 and E20 are already in all three programs. Before the first use of number 2 or 3 program **all three** CPUs with this version.
- Tested only on an emulated CPU (`tools/crosscheck/proposed.py`): every block alone and all together. Not tested in Keil or on hardware.
