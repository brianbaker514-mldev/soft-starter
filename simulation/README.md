# Simulation files

| Folder | Program | What it answers | Tested with |
|---|---|---|---|
| `matlab/` | MATLAB, any version since R2016b. No Simulink, no toolbox | Motor current and speed during the start, voltage over firing angle, error of the current measurement | GNU Octave 11.3 (not MATLAB itself) |
| `ltspice/` | LTspice, free | The circuits: gate drive, optotriacs, SCRs, current input, proposed circuits | LTspice 26.2.1 |
| `proteus/` | Proteus 8 or newer with the STM32 (Cortex-M3) models | **The real program code** of the three CPUs with display, buttons and bus | Emulated CPUs, **not in Proteus** |

**A good simulation does not replace the tests in `docs/GUIDE.md`.** The motor data are assumed values of a
typical 40 kW motor. The simulations do not contain heat, wiring faults, interference or the limits of the MTC300A.

## MATLAB

1. In MATLAB open the folder `simulation/matlab`.
2. Type one of these names in the Command Window:

| Command | Result |
|---|---|
| `run_motor_start` | soft start compared with direct start: current, speed, waveforms |
| `run_voltage_vs_angle` | motor voltage and current at each firing angle |
| `run_current_measurement` | error of the displayed current: present 1 kΩ with 10 µF, proposed 470 Ω with 10 nF |
| `run_check` | compares the model with the reference simulation in `docs/thesis/sim.c` |

3. All settings are in `ss_params.m`: motor, load, initial angle, end angle, ramp time. **Enter the data of your motor.**

Results with the delivered settings: direct start 896 A peak, soft start 407 A peak, full speed after 4.3 s.
Octave needs up to two minutes for one command.

## LTspice

Open a file, press **Run**, then click on a wire to see its voltage or on a part to see its current.
The measured values are in **View > SPICE Output Log**. Everything the files need is inside them or in LTspice.

| File | Question | Result |
|---|---|---|
| `1_gate_drive` | How late does the gate switch off? | C17 = 10 nF: 0.13 ms. 33 nF: 0.42 ms. **100 nF: 1.27 ms, too late** |
| `2_optotriac_current` | Is R61 = 150 Ω too small? | 150 Ω: 1.8 A, above the 1 A limit. 510 Ω: 0.78 A. The highest possible values are 3.3 A and 0.96 A |
| `3_three_phase` | Current and voltage with the motor at standstill | table below |
| `4_current_input` | Present and proposed burden | 470 Ω with 10 nF: 149.9 A for a true 150.0 A |
| `5_proposed_gate_enable` | Does the gate supply switch off when the CPU hangs? | yes, after 34 ms |
| `6_proposed_hardware_trip` | At which current does the trip act? | 634 A peak |

Three independent calculations of the same case, RMS current of one phase, motor at standstill:

| Angle | LTspice | MATLAB model | Firmware simulation (`sim.c`) |
|---|---|---|---|
| 60° | 464 A | 466 A | 467 A |
| 90° | 287 A | 294 A | 293 A |
| 105° | 155 A | 158 A | 158 A |
| 120° | 41 A | 42 A | 42 A |

LTspice is a little lower because its SCRs have a voltage drop.

The models of the SCR, optotriac, comparator, S8050 and AO3401A are simple ones, not from the manufacturers.
The files are written by `tools/gen_ltspice.py`. Save your own changes under a new file name.
