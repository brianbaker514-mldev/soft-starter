# Testing the program in Proteus

Yes: Proteus can run the compiled program of an STM32. But there are three limits:

1. **Proteus has no STM32F103VB.** The published device list has only the small types: STM32F103 C4, C6, R4, R6, T4, T6.
   Therefore each Keil project has a third target, **Proteus**, for the **STM32F103R6**. The control and
   protection code is the same. Only pins that the R6 does not have were moved.
2. **There is no ready project file here.** A `.pdsprj` file can only be made by Proteus itself. You draw the circuit
   once with the tables below, about 40 parts.
3. **It tests the program, not the power circuit.** Use LTspice and MATLAB for SCRs and motor. Your real pins
   (PE14, PD0 …) are not tested by it either.

> **DANGER: never program a file `..._proteus.hex` into the real board.** Its safety lock is open and example motor
> data are already marked as confirmed. For the board use only the targets Debug or Release.

You need Proteus with the option *VSM for ARM Cortex-M3*. Check it first: in the part list search `STM32F103R6`.

## 1. Compile

In each of the three Keil projects select the target **Proteus** (list next to the Load button) and press F7. The files are:

- `keil/fsd_control/Objects/Proteus/fsd_control_proteus.hex`
- `keil/fsd_measure/Objects/Proteus/fsd_measure_proteus.hex`
- `keil/fsd_hmi/Objects/Proteus/fsd_hmi_proteus.hex`

## 2. Three CPUs

Place three STM32F103R6. Double-click each one: **Program File** = its HEX file, **Crystal Frequency** = 8 MHz.
For all three: BOOT0 to GND, NRST through 10 kΩ to 3.3 V. In **Design > Configure Power Rails** set VDD to 3.3 V and
add VDDA to the same supply and VSSA to GND. Without this Proteus reports missing supply nets.

Bus:

| From | To |
|---|---|
| Display PA9 | Control PA10 **and** Measure PA10 |
| Control PA9 **and** Measure PA9 | Display PA10, with 4.7 kΩ to 3.3 V |

## 3. Display CPU (`fsd_hmi_proteus.hex`)

LCD: part `AMPIRE128X64`. Supply 5 V, contrast pin V0 as in the Proteus example, RST to 5 V.

| LCD pin | CPU pin | | Button to GND | CPU pin |
|---|---|---|---|---|
| DB7 | PB8 | | YES (OK) | PC0 |
| DB6 | PB9 | | UP | PC1 |
| DB5 | PB10 | | DOWN | PA5 |
| DB4 | PB11 | | START | PC2 |
| DB3 | PB12 | | STOP | PC3 |
| DB2 | PB13 | | SET (back) | PA7 |
| DB1 | PB14 | | | |
| DB0 | PB15 | | | |
| E | PB5 | | | |
| R/W | PB6 | | | |
| RS (D/I) | PB7 | | | |
| CS1 | PC11 | | | |
| CS2 | PC10 | | | |

Each button also needs 4.7 kΩ to 3.3 V. LED: PC6 (blinks).

## 4. Control CPU (`fsd_control_proteus.hex`)

| Signal | CPU pin | Connect to |
|---|---|---|
| Sync_A | PB11 | generator DPULSE, 0 to 3.3 V, 10 ms high, period 20 ms, start 0 ms |
| Sync_B | PA2 | the same, start 6.667 ms |
| Sync_C | PA4 | the same, start 13.333 ms |
| Sig_A, Sig_B, Sig_C | PB10, PA1, PA3 | GND (= the SCRs block, motor connected) |
| Gate A, B, C, **LOW = SCR on** | PA11, PB15, PB14 | oscilloscope, and the current model below |
| LED | PB12 | blinks slowly = running, fast = fault |

## 5. Measurement CPU (`fsd_measure_proteus.hex`)

| Signal | CPU pin | Connect to |
|---|---|---|
| Supply voltages UA, UB, UC | PA1, PA0, PC3 | DC generator **0.4875 V** = 380 V |
| Motor voltages AB, BC | PB0, PA2 | GND |
| Currents IA, IB, IC | PC0, PC1, PC2 | current model below |
| Heatsink switch | PC9 | 10 kΩ to 3.3 V, switch to GND (closed = too hot) |
| DI_1 interlock | PC7 | 10 kΩ to 3.3 V, switch to GND (closed = ready) |
| DI_2, DI_3, DI_4, DI_5 | PC6, PC8, PA11, PA12 | 10 kΩ to 3.3 V |
| Relays, **LOW = on** | PB12 contactor, PB13 start complete, PB14 fault, PB15 fan | LED with 1 kΩ to 3.3 V |
| LED | PB5 | blinks |

**Current model**, three times, one for each phase. It gives a current only while the gate is on:

    3.3 V ── emitter  PNP (BC557 or 2N3906)  collector ── R 5.1 kΩ ──┬── current input of the measurement CPU
                      base ── 1 kΩ ── gate pin of the control CPU    ├── 1 kΩ to GND
                                                                     └── 10 µF to GND

5.1 kΩ gives about 62 A while running. A real motor takes much more current during the ramp; this simple model does not.

## 6. Tests

Start with the display CPU and the LCD alone, then add the others. The simulation runs slower than real time:
all times below are the time in the Proteus status line.

| Do | Expected |
|---|---|
| Start the simulation, wait 5 s | 软启动器, state 就绪, 379 V |
| Press START | state 启动中, first gate pulses 120° (6.7 ms) after the rising edge of Sync, then earlier and earlier |
| Wait 3 s | state 运行, about 62 A, all three gates steadily LOW, relays contactor + start complete + fan on |
| Press STOP | gates HIGH at once |
| After 5 s press START, wait for 运行, then change 5.1 kΩ of phase A to 100 Ω | E06 过电流 within about 0.1 s, contactor relay off, fault relay on |
| Back to 5.1 kΩ, press OK to reset, SET (back) to close the message, then START | starts again after the restart delay |
| Remove one Sync generator while running | gates HIGH, E01 |
| Close the heatsink switch while running | gates HIGH, fault 散热器过热 |

The settings are already filled in: 73.8 A, 380 V, ramp 2 s, restart delay 5 s. You can change them in the menu; the access
code is 0000. They are lost when the simulation stops.

## 7. If it does not work

| Problem | Try |
|---|---|
| Nothing happens, no LED blinks | HEX file path, crystal 8 MHz, NRST high, BOOT0 low, VDDA/VSSA |
| LCD empty, but the LED blinks | set `LCD_CS_ACTIVE_HIGH` for `SIM_PROTEUS` to 1 in `hmi/target/board_hmi.h` and compile again: some LCD parts select with high |
| LCD halves exchanged | exchange CS1 and CS2 |
| 通讯中断 | the TX and RX wires of the bus, and that all three CPUs run |
| "Simulation is not running in real time" | normal with three CPUs at 72 MHz. The results stay correct |
| Program too large | check that the target is **Proteus**. The limit of the R6 is 32 KB |

What is tested: the three programs of this target were compiled with Clang and run together on emulated CPUs with exactly this
wiring (`tools/crosscheck/emulate_proteus.py`). Ready, ramp, running, stop, E06, reset and E01 gave the results above.
**Not tested:** the build in Keil and the simulation in Proteus itself.
