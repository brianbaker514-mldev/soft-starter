# Abstract {-}

This work describes the theory, design, implementation and simulated verification of a flexible starting device (soft starter) for a 40 kW three-phase induction motor. Three antiparallel thyristor pairs control the stator voltage by phase-angle control. Three STM32F103 microcontrollers share the work: one synchronises to the mains and fires the thyristors, one measures currents and voltages, and one serves the operator and moves data between the other two.

Four technical questions are treated in depth. First, how to obtain an accurate firing reference from an optocoupler whose switching threshold is unknown; the centre of the pulse is used, which cancels the threshold error. Second, how to drive six thyristors correctly with only three gate lines, including the case of a nearly unloaded motor whose current lags the voltage by almost 90°. Third, how to recover the true RMS value of a chopped current after the board has rectified and smoothed it. Fourth, how to keep the device in a safe state when any processor, wire or measurement fails.

The product source code was coupled without change to a model of supply, thyristors, motor and analogue circuit. In this simulation, a start with a 10 s ramp reduces the highest RMS current of the example motor from 470 A at the first full mains cycle of a direct start to 298 A, and the highest torque from 1020 N·m to 383 N·m. The simulation also exposed a design fault in the first firing scheduler: an unloaded motor was fed with direct current near the end of the ramp. The fault was corrected and the correction verified.

**No result in this document was measured on hardware.** All numbers come from calculation, from tests of the program on a PC, or from simulation with assumed motor data. Chapter 12 lists what must be measured before the device may be used.

# Status and use of this document {-}

- It has the form of a thesis: problem, theory, design, implementation, results, limits. It is technical documentation of the product. It has not been examined by a university, and it does not claim scientific novelty against the published literature.
- The text and the program were produced with an AI assistant. If parts are used in an academic work, the rules of the university on such help apply, and the measurements of chapter 12 have to be supplied by the author.
- Compliance with any standard is not claimed.
- The specification of the project is FSD-REQ-001, revision 0.1 [12]. Requirement numbers such as CTL-02 refer to it.
- How to build, test and operate the device step by step is described in `docs/GUIDE.md`.

# Symbols and abbreviations {-}

| Symbol | Meaning | Unit |
|---|---|---|
| α | firing angle, counted from the zero crossing of the phase voltage | ° |
| φ | lag of the current behind the voltage | ° |
| $U_{LL}$, $U_{ph}$ | line and phase voltage, RMS | V |
| $I_n$ | rated motor current | A |
| $T$ | mains period | s |
| $s$ | slip | – |
| $R_s, R_r$ | stator and rotor resistance, rotor referred to stator | Ω |
| $L_{ls}, L_{lr}, L_m$ | leakage and magnetising inductances | H |
| $\psi_r$ | rotor flux linkage | V·s |
| $T_e, T_L$ | motor torque, load torque | N·m |
| $J$ | moment of inertia of motor and load | kg·m² |
| $\tau$ | time constant | s |
| $f_s$ | sampling rate | Hz |

ADC: analogue-to-digital converter. CRC: cyclic redundancy check. CT: current transformer. HMI: human-machine interface (display and keys). ISR: interrupt service routine. NVM: non-volatile memory. PT: potential (voltage) transformer. RMS: root mean square. SCR: thyristor. SIL: software in the loop.

# Introduction

## Why a motor needs a starting device

An induction motor that is switched directly to the mains draws several times its rated current until it is almost at full speed. The consequences are a voltage dip in the supply, high forces in the windings, and a torque shock in the shaft, belt or gearbox. A soft starter reduces the voltage during the start and raises it gradually.

The rated current of a 40 kW motor follows from the shaft power $P$, the efficiency $\eta$ and the power factor:

$$ I_n = \frac{P}{\sqrt{3}\,U_{LL}\,\eta\,\cos\varphi} $$ {eq:in}

With the assumed values η = 0.92 and cos φ = 0.85 the result is 77.7 A at 380 V, 73.8 A at 400 V and 71.2 A at 415 V. These are estimates. The nameplate of the real motor decides. The program offers 73.8 A together with 380 V as pre-filled values; by {eq:in} these two do not belong together, which is one more reason why every value must be checked by the operator before the first start.

## Comparison of starting methods

Table: Starting methods for induction motors {tab:methods}

| Method | Voltage at the motor | Start current | Start torque | Remarks |
|---|---|---|---|---|
| Direct on line | full | 100 % (reference) | 100 % | simplest, highest stress |
| Star-delta | $1/\sqrt{3}$ | 33 % | 33 % | second peak at the change-over, six motor leads |
| Autotransformer | $k$ | $k^2$ in the supply | $k^2$ | large and heavy |
| Thyristor soft starter | variable | about proportional to $U$ | proportional to $U^2$ | no moving parts, harmonics during the start |
| Frequency converter | variable, with frequency | about rated current | up to rated and more | full torque at low speed, highest cost |

The soft starter does not create torque. At a voltage of $k\,U_n$ the torque falls with $k^2$, the current only with $k$. It therefore suits loads with a low torque at low speed, such as pumps and fans, and is a poor choice for loads that need full torque from standstill.

## Aims and scope

In scope are: synchronisation, firing, an open-loop start ramp, measurement of current and voltage, protection, operation with a Chinese-language display, communication between the three processors and storage of the settings. Not implemented are current-limit control, torque control, soft stop, remote control and control of a bypass contactor. The specification lists these as optional.

## Contributions of this work

1. A firing reference from the pulse centre, independent of the switching threshold of the optocoupler (section 5.1).
2. A firing schedule for six thyristors on three shared gate lines, with an analysis of its limits and of a design fault found by simulation (sections 5.3 to 5.6).
3. Reconstruction of a rectified, smoothed current for true-RMS measurement, with an error analysis (chapter 6).
4. A distributed protection concept in which every link of the chain fails towards "gates off, contactor open" (chapter 8).
5. A simulation that runs the unchanged product code against a motor model (chapter 10). All programs that produce the results are in `docs/thesis/`.

These are engineering solutions for this board. Their individual elements are known in the field; see [1], [2] and [4].

# Theory of the three-phase voltage controller

## Circuit

{fig:power} shows the power circuit. Two antiparallel thyristors lie in each line. The star point of the motor is not connected to the neutral conductor. Current can therefore flow only if at least two phases conduct at the same time.

![Power circuit. The neutral conductor serves the synchronisation only.](power)

A thyristor starts to conduct if it is forward biased and receives a gate pulse. It then stays on without a gate signal as long as its current is above the holding current, and turns off at the natural zero crossing of its current. A thyristor cannot be switched off through its gate. This fact shapes the whole protection concept: after "gates off" the current continues until its next zero crossing, and a shorted thyristor can be interrupted only by a contactor or fuse.

## Resistive load

For a resistive star-connected load without neutral, three modes follow from the condition that two or three phases conduct. With $U_{ph}$ as the RMS value of the supply phase voltage, the RMS voltage at the load is:

$$ U_o = \sqrt{6}\,U_{ph}\sqrt{\frac{1}{\pi}\left(\frac{\pi}{6}-\frac{\alpha}{4}+\frac{\sin 2\alpha}{8}\right)} \quad (0 \le \alpha < 60^\circ) $$ {eq:m1}

$$ U_o = \sqrt{6}\,U_{ph}\sqrt{\frac{1}{\pi}\left(\frac{\pi}{12}+\frac{3\sin 2\alpha}{16}+\frac{\sqrt{3}\cos 2\alpha}{16}\right)} \quad (60^\circ \le \alpha < 90^\circ) $$ {eq:m2}

$$ U_o = \sqrt{6}\,U_{ph}\sqrt{\frac{1}{\pi}\left(\frac{5\pi}{24}-\frac{\alpha}{4}+\frac{\sin 2\alpha}{16}+\frac{\sqrt{3}\cos 2\alpha}{16}\right)} \quad (90^\circ \le \alpha \le 150^\circ) $$ {eq:m3}

These are the standard textbook results [2]. The expressions join without a step at 60° and 90°, give 1 at α = 0 and 0 at α = 150°. Beyond 150° no line voltage is left in the forward direction, so 150° is the end of the control range. The product limits the angle to 120° (section 5.7).

- **Mode 1** (α below 60°): two or three thyristors conduct in turn.
- **Mode 2** (60° to 90°): always two conduct.
- **Mode 3** (above 90°): two or none conduct. The current of each phase has two separate humps per half cycle. A thyristor must therefore be fired **twice** per half cycle, 60° apart.

The last point sets the minimum gate window. When phase B fires, phase A must be gated again, otherwise there is no return path. A window of at least 60° satisfies this; the product uses 65° or more.

## Inductive load and the critical angle

With an inductive load the current flows beyond the zero crossing of the voltage. Let $\varphi=\arctan(\omega L/R)$. If α is smaller than φ, the current of the previous half cycle has not yet ended when the next thyristor is due. With gates that are long enough, conduction becomes continuous and the full voltage lies at the load. The range α < φ gives no control at all. The effective control range is

$$ \varphi < \alpha < 150^\circ $$ {eq:range}

{fig:vchar} shows the current as a function of the angle, computed with the real firing code. For the resistive load the simulated values agree with equations {eq:m1} to {eq:m3} within 0.0020 of the full value for all simulated angles above 30°. At 30° and below, the product switches to continuous gating (section 5.5) and the simulated value is exactly 1.

![Left: RMS current of a star-connected load against the firing angle, relative to full voltage. Right: harmonics of the current for a load with φ = 60°.](vchar)

![Supply voltage, load voltage and current of one phase for a load with φ = 30°, at three firing angles. All quantities are relative to the peak phase voltage and its current.](waves)

A motor at standstill has a large φ (70° for the example motor), and a motor that runs without load has an even larger one (87°). Two consequences follow:

- A start at an angle of 80° is almost a direct start. In the simulation, initial angles of 60° and 80° caused an overcurrent trip after 0.08 s. The setting range of the initial angle is 60° to 120° and the offered value is 120°.
- Most of the ramp from 120° down to 10° has no effect: the example motor receives full voltage as soon as α is below about 80°. The effective ramp is shorter than the set ramp time.

## Harmonics

The current of the controlled motor contains harmonics of the order $6k\pm1$. Harmonics divisible by 3 cannot flow without a neutral connection, and even harmonics are absent as long as both half waves are equal. {tab:harm} lists the simulated values for φ = 60°. Large relative values at large angles belong to small currents.

Table: Current harmonics in percent of the fundamental, load with φ = 60°, simulated {tab:harm}

{{harm}}

Even harmonics or a direct component in the current are signs of unequal half waves, that is, of a missing thyristor or a wrong reference. They are the right thing to look for in the first tests.

## Accuracy of the firing angle

An angle error $\Delta\alpha$ that is the same for all six thyristors changes only the voltage. The sensitivity follows from {eq:m3}; for a resistive load it is greatest near 90°, where one degree changes the voltage by about 1.1 % of the full value. An error between the two directions of one phase is more serious, because it produces a direct component. One microsecond corresponds to 0.018° at 50 Hz and 0.0216° at 60 Hz, so the time base of the program is much finer than the target of 1° in the specification.

# The induction motor during a soft start

## Equivalent circuit

With the slip $s$ and the rotor values referred to the stator, the torque of the machine is

$$ T_e = \frac{3\,I_r^2\,R_r/s}{\omega_s},\qquad \omega_s = \frac{2\pi f}{p} $$ {eq:te}

where $p$ is the number of pole pairs. Since $I_r$ is proportional to the voltage, $T_e$ is proportional to $U^2$ at every slip.

Table: Assumed parameters of the example motor (star equivalent, 4 poles, 400 V, 50 Hz) {tab:motor}

| Quantity | Value | Quantity | Value |
|---|---|---|---|
| $R_s$ | 0.100 Ω | $R_r$ | 0.070 Ω |
| $L_{ls}$ | 0.75 mH | $L_{lr}$ | 0.75 mH |
| $L_m$ | 25 mH | rated load torque | 261 N·m |
| friction torque | 6 N·m | $J$ unless stated | 2.0 kg·m² |

These values were **chosen**, not measured. They were selected so that the calculated motor resembles one of 40 kW: at a slip of 2 % the equivalent circuit gives 69.4 A, 256 N·m and cos φ = 0.865. At standstill and full voltage it gives 468 A (6.3 times 73.8 A), 276 N·m and φ = 70°. The breakdown torque is 843 N·m, higher than that of many real motors. Iron losses are not modelled.

![Torque and current of the example motor from the equivalent circuit, at three voltages, with the square-law load.](motor)

## Dynamic model

For the simulation the machine is described in the stator frame by the stator currents and the rotor flux [3]. In complex notation, with $\tau_r = L_r/R_r$, $k_r = L_m/L_r$ and the electrical speed $\omega$:

$$ \underline{u}_s = R_e\,\underline{i}_s + L_\sigma\frac{d\underline{i}_s}{dt} + \underline{e} $$ {eq:st}

$$ \underline{e} = k_r\left(-\frac{1}{\tau_r}+j\omega\right)\underline{\psi}_r,\qquad R_e = R_s + k_r\frac{L_m}{\tau_r},\qquad L_\sigma = L_s - k_r L_m $$ {eq:emf}

$$ \frac{d\underline{\psi}_r}{dt} = \frac{L_m}{\tau_r}\underline{i}_s - \left(\frac{1}{\tau_r}-j\omega\right)\underline{\psi}_r $$ {eq:psi}

$$ T_e = \frac{3}{2}\,p\,k_r\left(\psi_{r\alpha}i_{s\beta}-\psi_{r\beta}i_{s\alpha}\right),\qquad J\frac{d\omega_m}{dt} = T_e - T_L $$ {eq:mech}

This form has a practical advantage. Seen from the terminals, each phase is a resistance, an inductance and a known voltage source $e_k$. A phase whose thyristors are off is simply left out. For the set $C$ of conducting phases, the potential of the star point follows from the condition that the currents add up to zero:

$$ u_N = \frac{1}{|C|}\sum_{k\in C}\left(u_k - e_k\right),\qquad L_\sigma\frac{di_k}{dt} = u_k - u_N - e_k - R_e i_k $$ {eq:star}

A phase belongs to $C$ if its gate line is on or its current is not zero. Because each gate line serves both thyristors of a pair, a gated pair acts as a closed switch in both directions.

## Load, acceleration and heat

The time to reach speed is

$$ t_a = \int_0^{\omega_m}\frac{J}{T_e(\omega)-T_L(\omega)}\,d\omega $$ {eq:ta}

If the voltage is too low for $T_e > T_L$, the motor stands still and heats up. During acceleration against an ideal inertia, the heat in the rotor equals the kinetic energy $\tfrac12 J\omega_s^2$, whatever the voltage. A lower voltage makes the start longer, and with load torque the total heat rises. **A soft start reduces peak current and torque. It does not reduce the heating of the motor.** The simulation in section 11.3 confirms this.

# System design

## Architecture

![System structure. The processors exchange data only through the bus.](arch)

The board prescribes the use of three processors. The division of tasks follows one rule: no processor needs another one to reach the safe state.

Table: Division of tasks {tab:tasks}

| Processor | Tasks | Own reaction to a fault |
|---|---|---|
| Control | synchronisation, firing, state machine, protection, settings in flash | gates off |
| Measurement | true RMS, frequency, fast overcurrent trip, relays, fan | contactor relay DO1 off |
| HMI | display, keys, bus master, relays measured data | if it fails, the others stop receiving data and shut down |

The measurement and the control processor are not connected directly: both transmit on the same net and both listen to the HMI. Protection data must pass through the HMI. This is a weakness of the board, not a wish of the design. It is contained in three ways: the age of the data is carried along and limited; the measurement processor opens the contactor by itself on overcurrent; and loss of the bus leads to a trip on both sides.

## Structure of the software

Table: Layers {tab:layers}

| Layer | Content | Depends on |
|---|---|---|
| `common/` | protocol, codes, parameter table | nothing |
| `<cpu>/core/` | algorithms and logic of one processor | `common/` |
| `<cpu>/target/` | registers, interrupts, pin assignment | `core/`, `drivers/` |
| `drivers/` | clock, watchdog, UART, CMSIS | chip |

The `core/` layer contains no register access. It therefore runs unchanged on a PC, and the tests and the simulation of this work execute exactly the code that runs in the product. All memory is allocated statically. The program uses no operating system and no manufacturer library except the register definitions.

## Timing in the control processor

![Execution levels of the control processor.](layers)

All events that affect the gates have the same highest priority. They cannot interrupt each other, so the firing data need no locks. The 1 ms tick runs at this level too and switches the gates off if the synchronisation or the permission of the main loop is missing.

The clock comes from an 8 MHz crystal multiplied to 72 MHz. Timer TIM2 counts microseconds. The accuracy of the crystal hardly matters for the angle, because the mains period is measured with the same clock. If the crystal fails, the clock security system raises an interrupt that switches the gates off and restarts the processor.

# Synchronisation and firing

## Zero crossing from the pulse centre

An optocoupler in series with 120 kΩ turns on while the phase voltage is positive against N. It needs a minimum current, so its pulse is shorter than half a period: it begins at an angle δ and ends at 180° − δ. The value of δ depends on the part, its age and its temperature. An edge taken as the zero crossing would be wrong by δ.

The error is symmetric. For the rising edge $t_r$ and the falling edge $t_f$, the centre is the voltage peak at 90°, independent of δ:

$$ t_0 = \frac{t_r+t_f}{2}-\frac{T}{4} $$ {eq:zc}

What remains is an error of the turn-on and turn-off delays of the optocoupler: a difference $\Delta t$ shifts the reference by $\Delta t/2$. This error is constant and can be removed with the parameter 同步偏移 (sync offset, ±10°).

The period is smoothed with a first-order filter, $T \leftarrow T + (T_{new}-T)/4$. The next zero crossing is predicted from the last one.

## Checks on the synchronisation

Table: Conditions for a valid synchronisation {tab:sync}

| Check | Limit | Purpose |
|---|---|---|
| Period | 15.1 to 22.3 ms (66.2 to 44.8 Hz) | wrong or missing supply |
| Change of period | below 5 % from cycle to cycle | interference |
| Pulse width | 30 to 55 % of the period | false edges |
| Good cycles in succession | 5 | settling |
| Time since the last good pulse | 30 ms | loss of a phase |
| Displacement between phases | 120° and 240°, each ±15° | phase sequence, exchanged wires |

If one check fails, the synchronisation is invalid at once. The gates are switched off in the same interrupt, or, for a missing pulse, in the 1 ms tick that finds the time-out.

## Six thyristors on three gate lines

The specification asks for six controlled paths. The board has three gate signals, one per antiparallel pair. Six firing events per period are produced as two windows per phase and period. A pulse reaches both thyristors of a pair, but only the one that is forward biased turns on.

![Top: reference, sync pulse and gate windows of one phase at α = 90°. Bottom: limits of the gate window against the firing angle.](firing)

![Gate windows of the three phases at α = 90°. At every firing instant a second phase is gated, so a closed path exists.](pattern)

The windows must meet two conditions.

**Lower limit.** The window must be at least 60° wide (section 2.2).

**Upper limit.** The window must end before the opposite thyristor of the same pair is due, at 180° + α, with enough distance. With a width of 65°:

$$ \alpha + 65^\circ < 180^\circ + \alpha $$ {eq:up}

This is always met with a margin of 115°. In mode 3 there is a further condition: the window must not continue into a range in which a reverse line voltage and a second gated phase coincide. At α = 140° the window ends at 205°. The line voltage between A and C is positive from 30° to 210°, and phase C is gated from 200° to 265° in the reference frame of A, so conduction in the overlap still has the intended direction.

## Current lag at small angles

The first version of the scheduler used the constant width of 65°. The simulation showed that this is wrong for small angles. If α + 65° < φ, the gate is already off when the lagging current of the other direction reaches zero. The thyristor that should take over receives no pulse, the pair conducts in one direction only, and the motor is fed with direct current.

Two measures were taken. The window now closes at 105° at the earliest, which covers the largest possible lag of 90° with 15° in reserve:

$$ w(\alpha) = \max\left(65^\circ,\;105^\circ-\alpha\right) $$ {eq:win}

This alone is not enough, as the next section shows.

## Stability of the symmetric state

Consider a purely inductive phase that is fired at α < 90° while its current is zero. The current rises until 180° and falls back to zero at 360° − α. The window of the opposite thyristor, from 180° + α to 180° + 105°, passes while the first one still conducts. It never fires. The half-wave state therefore sustains itself, although the symmetric state is possible at the same angle. The system has two stable states, and one missed firing can move it from the good one to the bad one.

The simulation confirms this. With the first correction alone, one missed firing at α = 15.5° left an unloaded motor with direct components of about 32 A and 36 A in two phases until the end of the ramp. With continuous gating the pair acts as a closed switch, a direct component decays with the time constant of the motor, and the half-wave state cannot exist.

The final rule is therefore: **at α ≤ 30° the gates stay on without interruption.** For a resistive load, 30° already gives 97.8 % of the voltage; for every load with φ above 30° the voltage is full, so the change-over causes no step.

## Result of the correction

![Motor without load. Left: phase currents at α = 15°. Right: RMS currents of two phases and peak torque over the whole start.](defect)

Before the correction, the simulated motor without load tripped with E17 (current unbalance) 0.13 s after the ramp had ended. From about α = 21° on, it showed a pulsating torque of 173 N·m peak against a mean of 6 N·m. After the correction the start completes, and both a missed firing at 55° and one at 15.5° die out within about 0.2 s.

Between 30° and φ the theoretical possibility of the half-wave state remains. No simulated case remained in it. Its effect would be limited by the unbalance protection.

## Hardware implementation

Timer TIM2 holds one compare register per phase. At each match the interrupt sets the gate mode in timer TIM1 and loads the time of the next event. TIM1 gives a steady level; a pulse train for pulse transformers is possible as a setting. One bit, MOE, switches all gate outputs to the inactive level in hardware. It is set at a single place in the program.

A firing time that is less than 20 µs ahead is moved to the next half cycle, so a changed angle can never cause a late pulse.

**Drive circuit.** Two inverters separate the processor from the LEDs of three optotriacs MOC3052, which are connected in series to +5 V. A low pin switches the thyristors on. The optotriacs connect the two gates of a pair through 150 Ω. The current takes the way through the gate of the thyristor that has forward voltage, so one signal serves both directions. After turn-on the voltage collapses and the optotriac turns off by itself; as long as the LED is on, it fires again when voltage returns. This is why a steady level is sufficient. During a reset the pull-up resistors hold the thyristors off.

**Delay when switching off.** Between the inverters a diode charges a capacitor quickly, and 10 kΩ discharges it slowly. The gate therefore turns off late by a time $t_d$. Its value is unknown, because the capacitor has no value on the sheet. The delay extends the window of section 5.3. If two phases are still gated when the line voltage between them reverses at 210°, a thyristor of the opposite direction fires at once. The condition is

$$ \alpha + 65^\circ + \omega t_d < 210^\circ $$ {eq:delay}

Table: Simulated current relative to full voltage, load with φ = 30°, 50 Hz {tab:delay}

| Firing angle | no delay | 0.3 ms | 1 ms |
|---|---|---|---|
| 120° | 0.111 | 0.111 | 0.111 |
| 130° | 0.048 | 0.048 | 0.048 |
| 140° | 0.010 | 0.010 | **1.000** |

With a resistive load the same jump to full voltage occurred at 140° already with 0.3 ms and at 130° with 1 ms. A soft start would become a direct start. The initial angle was therefore limited to 120°, where the simulation stayed correct with delays up to 1.5 ms at 50 and 60 Hz. The delay must be measured on the device.

# Measurement

## Signal chain

Table: Scaling of the measured quantities {tab:scale}

| Quantity | Chain | One ADC step | Full scale |
|---|---|---|---|
| Current | CT 300/5, then 5 A/2.5 mA, 1 kΩ | 0.097 A | 396 A (mean of the rectified current) |
| Phase voltage | 450 kΩ, transformer 1:1, 1 kΩ | 0.36 V | 1485 V |
| Line voltage at the motor | 350 kΩ, transformer 1:1, 1 kΩ | 0.28 V | 1155 V |

The transformer ratio is a parameter (互感变比, 120.0 A per mA for the chain above). It must be compared with the parts that are really fitted. For a sinusoidal current the full scale of 396 A corresponds to an RMS value of about 440 A, or 6.0 times 73.8 A. **Above this the input clips.** An overcurrent limit near the upper end of its setting range (600 %) would therefore act as a sensor fault E14 instead of E06. The device still trips.

## Problem

The secondary current passes a bridge rectifier and then 1 kΩ in parallel with 10 µF. The time constant is 10 ms, half a mains period. The ADC sees an almost smooth voltage. Its value follows the mean of the rectified current, not the RMS value. The factor between the two is 1.11 for a sine but changes with the waveform: for the chopped currents tested here a meter calibrated for a sine reads 29 to 37 % too low. Protection based on it would act too late, exactly during the start.

## Reconstruction

The transformer acts as a current source. If $i$ is the rectified current, the node equation gives

$$ i\,R = v + \tau\frac{dv}{dt},\qquad \tau = RC $$ {eq:rec}

The right side contains only the measured voltage. Discretised between two samples with the trapezoidal rule:

$$ \hat{x}_n = \frac{v_n+v_{n-1}}{2} + \tau f_s\,(v_n-v_{n-1}) $$ {eq:recd}

At $f_s$ = 4 kHz and τ = 10 ms the factor $\tau f_s$ is 40. The RMS value is taken over 400 samples, which is 100 ms: exactly 5 periods at 50 Hz and 6 at 60 Hz.

![Top: rectified chopped current and the voltage seen by the ADC. Bottom: reconstructed current.](front)

## Noise

The reconstruction is a differentiator and amplifies noise. For uncorrelated noise with standard deviation $\sigma_v$ per sample:

$$ \sigma_x = \sigma_v\sqrt{(0.5+\tau f_s)^2+(0.5-\tau f_s)^2} \approx \sqrt{2}\,\tau f_s\,\sigma_v = 56.6\,\sigma_v $$ {eq:noise}

This noise adds to the RMS value as a square:

$$ I_{meas} = \sqrt{I^2+\sigma_x^2}\approx I\left(1+\frac{\sigma_x^2}{2I^2}\right) $$ {eq:bias}

A numerical check: the test model uses 0.7 steps of noise and 0.29 steps of quantisation per conversion. Four conversions are averaged, so $\sigma_v$ = 0.38 steps, and $\sigma_x$ = 21.4 steps or 2.1 A. At 20 % of 73.8 A this predicts an error of +1.0 %. The simulated error for a sine is +0.95 %. The theory explains the measured limit: the error grows with the inverse square of the current.

## Component tolerance

If the real time constant is $\tau(1+\varepsilon)$, the reconstruction returns a mixture of the true signal $x$ and the smoothed signal $v$:

$$ \hat{x} = v + \frac{x-v}{1+\varepsilon} $$ {eq:tol}

For a capacitor that is 20 % too small the alternating part is overestimated by 25 %. Electrolytic capacitors have tolerances of this size and change with age and temperature. {tab:meas} shows the effect. The remedy is a change of parts: with about 10 nF instead of 10 µF the time constant is 10 µs, the parameter 滤波常数 is set to 0, and the program works as an ordinary true-RMS meter. The burden of the current channels must then be reduced from 1 kΩ to 470 Ω and the parameter 互感变比 set to 255.3. Without the smoothing the ADC sees the peaks, and with 1 kΩ its range ends at 396 A: the simulated start then trips with E14. With 470 Ω the start completes, with an error of −0.13 % in running and −2.6 % during the ramp.

Table: Simulated error of the current measurement {tab:meas}

| Waveform | Current | Error with reconstruction | Error without it |
|---|---|---|---|
| Sine, 50 Hz | 20 % / 100 % / 300 % | +0.95 / 0.00 / −0.05 % | +0.3 % |
| One hump per half wave, 50 Hz | 20 % / 100 % / 300 % | +0.95 / −0.14 / −0.27 % | −36.4 % |
| Two humps per half wave, 50 Hz | 20 % / 100 % / 300 % | +0.27 / −0.68 / −0.68 % | −28.8 % |
| Two humps per half wave, 60 Hz | 20 % / 100 % / 300 % | −0.41 / −1.08 / −1.04 % | −28.9 % |
| Two humps, capacitor 20 % too small | 100 % | +14.4 % | |
| Two humps, capacitor 20 % too large | 100 % | −10.0 % | |

The negative error of the pointed waveforms comes from the finite sampling rate: a sampling interval is 4.5° at 50 Hz and 5.4° at 60 Hz.

## Dynamic error

The displayed value is the RMS value of the last 100 ms. While the current rises during a ramp the value lags behind. In the simulated start it was 3 to 5 % too low between 1 and 2.5 s and correct to 0.01 % in the steady state. The fast overcurrent function does not use this value; it evaluates every single mains cycle.

## Frequency

The frequency in the measurement processor is found from the instants at which the reconstructed voltage of phase A falls below 40 % of its RMS value, with linear interpolation. The start decision uses the more accurate frequency of the control processor.

# Start control

## State machine

![States of the control processor. A STOP is also possible from STARTING and RAMP_DONE.](states)

"Ramp done" and "running" are kept apart. The end of the ramp proves only that the voltage is full. The motor counts as started when its current has stayed below the limit 完成电流 for 0.5 s. If this does not happen within the maximum start time, the start ends with fault E12. The device has no speed sensor, and it does not claim to know the speed.

## Ramp

With $x = t/t_{ramp}$ between 0 and 1:

$$ \alpha(x) = \alpha_0 - (\alpha_0-\alpha_1)\,g(x),\qquad g_{lin}(x)=x,\quad g_S(x)=3x^2-2x^3 $$ {eq:ramp}

The calculation uses integers with a resolution of 0.1°. The tests show for a 10 s ramp that the angle never rises and never changes by more than 0.1° per millisecond.

![Linear ramp and S-curve, and the resulting voltage at a resistive load.](ramps)

The control is open loop: the measured current protects the motor but does not influence the angle. The advantage is a simple and predictable behaviour without stability problems. The price is that the current depends on the load and the inertia.

## Conditions for a start

A start needs all of the following: settings complete and consistent, both hardware locks released, valid synchronisation, correct phase sequence and frequency, bus and measurement alive, voltage within limits, heatsink cool, external interlock closed if used, mains voltage visible across every thyristor pair, thermal model below 70 %, restart delay over. Each missing condition is one bit, and the display shows it in words.

The check of the voltage across the thyristor pairs deserves a remark. A single shorted pair causes no current while the other two pairs block, because the circuit has no return path. It cannot be found by measuring current. It is found because the voltage across this pair is missing. The next start is then refused with 可控硅或电机.

# Protection and safety

## Principle

- The outputs are set to the inactive level before anything else is initialised.
- Gate pulses need the agreement of several independent parts: valid synchronisation, state machine, hardware lock, and a main loop that is alive.
- The contactor relay is energised only while everything is in order. Loss of supply, reset or a broken bus opens it.
- After a reset the device never starts by itself. A fault remains stored until the operator resets it, and the reset is refused while the cause is present.

**Limits.** This is a function of ordinary, single-channel electronics. It is not a safety function in the sense of machine safety standards. An emergency stop, short-circuit protection and disconnection must be built independently of it.

## Protection functions

Table: Faults, conditions and delays {tab:faults}

{{faults}}

E15 is reserved: an inconsistent configuration is already caught before the start.

## Overcurrent in two stages

The measurement processor compares the RMS value of every mains cycle with the limit. Two consecutive cycles above it open the contactor relay without any use of the bus. The control processor receives the same information over the bus and switches the gates off.

In the simulated blocking of the rotor at full voltage, the relay opened after 47 ms and the gates went off after 78 ms. The mechanical delay of the contactor comes on top and is not included.

Overcurrent protection by software is too slow for a short circuit. Within the first half cycle only a fuse can protect the thyristor. It must satisfy

$$ \left(\int i^2 dt\right)_{fuse} < \left(\int i^2 dt\right)_{SCR} $$ {eq:fuse}

with the values from the data sheets of the parts that are fitted.

## Thermal model of the motor

The heating is modelled as a first-order system driven by the square of the relative current:

$$ \tau_{th}\frac{d\theta}{dt} = \left(\frac{I}{I_n}\right)^2-\theta,\qquad \text{trip at } \theta = 1.125^2 = 1.2656 $$ {eq:th}

From the cold state the trip time is

$$ t_{trip} = -\tau_{th}\,\ln\left(1-\frac{1.2656}{(I/I_n)^2}\right) $$ {eq:trip}

With $\tau_{th} = 40\,s$ times the class number, the trip time at 7.2 times the rated current is 0.989 times the class number in seconds. This matches the usual definition of a trip class at 7.2 times the set current. Below 112.5 % the model never trips.

![Trip time of the overload model. Dotted: starting from the steady state at rated current.](thermal)

After a reset the previous heating is unknown. The model then starts at 60 % of the trip level. The model uses one time constant for heating and cooling; a motor at standstill, with its fan stopped, cools more slowly. The restart delay must cover this.

## Response to single failures

Table: Effect of single failures {tab:fmea}

| Failure | Detection | Result |
|---|---|---|
| Control program hangs | watchdog, 0.27 to 0.53 s | reset, gates off, no restart |
| Control crystal stops | clock security interrupt | gates off, reset |
| Measurement program hangs | watchdog; data age above 350 ms | relays drop, E04 |
| HMI hangs or cable breaks | no poll for 500 ms on both sides | E04 or E05, contactor opens |
| Disturbed frames | CRC, length, request number | frame ignored, next poll replaces it |
| One sync wire breaks | time-out 30 ms | gates off, E01 |
| Phase sequence reversed | displacement of the sync signals | start refused, or E02 |
| One thyristor pair shorted, at rest | no voltage across the pair | start refused |
| Two pairs shorted, at rest | current with gates off | E13, contactor opens |
| One thyristor does not fire | unequal currents | E17, or E08 |
| Current transformer open | current of one phase zero | E08 while running |
| Heatsink switch wire broken | **not detected** | board uses normally-open contacts |
| Power fails while settings are saved | CRC of the record | previous record is used |
| START key stuck at power-up | key counts as pressed from the beginning | no start |
| Gate drive defective or U19 of a wrong type | **not detected** | thyristors on without command: check first |

# Communication, storage and operation

## Bus protocol

The bus runs at 57 600 baud with 8 data bits and no parity. The HMI is the only master. A slave drives the common line only while it answers.

Table: Frame format {tab:frame}

| Bytes | Field | Content |
|---|---|---|
| 1 | start | 0xA5 |
| 1 | version | 1 |
| 1, 1 | destination, source | 1 HMI, 2 control, 3 measurement |
| 1 | type | see appendix C |
| 2 | request number | repeated in the answer |
| 1 | length | 0 to 48 |
| 0 to 48 | content | little-endian |
| 2 | CRC | polynomial 0x1021, start value 0xFFFF |

A 16-bit CRC detects every error burst of up to 16 bits. The share of other random errors that it misses is about $2^{-16}$. Selection of polynomials for such short messages is discussed in [6].

![Bus occupation in normal operation. The gaps are estimates of the processing time.](bus)

One cycle of control poll and measurement poll takes about 33 ms. The age of a measured value at the control processor is therefore at most about 100 ms (window) plus one to two bus cycles in undisturbed operation. The limit is 350 ms.

**Start command.** It carries the session number of the control processor, which changes at each reset, and the clock value from its last status message. A command that is older than 400 ms or belongs to an earlier session is refused. It is never repeated automatically. An unintended start by a delayed message is thereby excluded.

**Stop.** It is not a single message but a flag in every poll until the control processor reports that it has stopped. A lost frame only delays it by one cycle.

**Settings.** The control processor holds the only valid copy. It checks access code, range and state, stores the value in flash, and only then answers. The display reports success only after this answer.

## Storage of the settings

![Record store in the last 4 KB of the flash memory, and the structure of one record.](nvm)

Flash memory can be erased only in pages, and an interruption of the supply during erasing or writing must not destroy the settings. Every save therefore writes a new record into the next free slot. The start mark is written last, so an incomplete record is never valid. The page with the newest valid record is never erased. The test interrupts the supply at every single flash operation and finds a valid record each time.

Sixteen saves use every page once. With the 10 000 erase cycles that data sheets usually state for this memory type, about 160 000 saves are possible.

## Display and keys

The display has 128 × 64 pixels without a character generator of its own. The program draws into a memory image of 1024 bytes with its own glyphs, 12 × 12 pixels for Chinese and 6 × 12 for numbers. The image is transferred in 16 parts, one every 5 ms, so a transfer never blocks the bus.

![The screens of the operator interface, drawn by the product code.](display)

Table: Key functions {tab:keys}

| Position | Label | Function |
|---|---|---|
| top left | 返回 | back, cancel |
| top middle | ▲ | up, higher value |
| top right | 确认 | open, save, reset a fault |
| bottom left | 启动 | start, only on the home screen in the state 就绪 |
| bottom middle | ▼ | down, lower value |
| bottom right | 停止 | stop, on every screen |

Which processor pin belongs to which position is set in `key_raw()` in `hmi/target/main.c`. The assignment has to be adapted to the real panel; the program text contains the instructions.

Keys are sampled every 5 ms and accepted after 4 equal samples. STOP has priority over all other keys.

# Verification method

## Levels

Table: Tests {tab:tests}

| Test | Object | Checks | Failed |
|---|---|---|---|
| `test_firing` | synchronisation, windows, ramp; 4 frequencies, 3 optocoupler thresholds, 7 angles, both sequences | 39 570 | 0 |
| `test_nvm` | storage with supply failure at every step | 5 645 | 0 |
| `test_proto` | frames, disturbed and shifted data | 202 | 0 |
| `test_rms` | measuring error with 3 waveforms | 74 | 0 |
| `test_system` | all three programs, operated by key presses, with injected faults | 86 033 | 0 |
| `emulate.py` | compiled program on an emulated processor: timer registers | 14 | 0 |

The highest error of the firing angle in `test_firing` is 0.042°. It contains the algorithm but not the reaction time of the interrupts, which adds microseconds.

All three programs compile for the target processor with Clang and use 12.4 KB, 7.7 KB and 17.9 KB of 128 KB flash (control, measurement, HMI), and 0.8 KB, 1.7 KB and 2.1 KB of 20 KB static RAM, plus 2 KB of stack each. **They have not been compiled with Keil µVision by the author.**

## Software in the loop

![Structure of the simulation.](sil)

The simulation has a step of 1 µs, the same as the time base of the product. In each step the model computes supply, conduction state and motor. Edges of the sync signals are passed to the firing code at their exact time, and the gate events act on the thyristors. The analogue circuit and the ADC are modelled with 12-bit resolution, and the application runs once per millisecond.

**Validation of the model.** The resistive case agrees with the analytical solution within 0.0020 (section 2.3). The steady state of the motor under load gives 69.6 A at a slip of 2.0 %, the equivalent circuit 69.4 A.

**Simplifications.**

- The supply is stiff. Real voltage dips lower current and torque.
- No saturation and no current displacement in the rotor bars. Real motors usually draw more current at full voltage and develop more starting torque than this model.
- The thyristors are ideal. Latching and holding current, voltage drop and recovery are absent.
- The delay of the contactor is not included.
- All motor data are assumed.

The results show relations and orders of magnitude. They must not be used as settings.

# Results

## Direct start and soft start

![Start of the example motor with a square-law load and J = 2 kg·m².](start)

Table: Comparison of simulated starts {tab:start}

| | Direct | Ramp 10 s, 120° to 10° | S-curve 10 s |
|---|---|---|---|
| Highest RMS current (one cycle) | 552 A in the first cycle, 470 A afterwards | 298 A | 321 A |
| Relative to 73.8 A | 7.5 / 6.4 | 4.0 | 4.3 |
| Highest instantaneous current | 898 A | 405 A | 440 A |
| Highest torque | 1020 N·m | 383 N·m | 438 N·m |
| Time to 95 % speed | 0.8 s | 4.3 s | 4.8 s |

The value of 552 A in the first cycle contains the direct component of the switching transient. The highest current of the soft start occurs at about half speed, when α is 84°.

The motor reaches its speed long before the ramp ends. The reason is given in section 2.3: below α ≈ 80° the voltage is practically full. The S-curve starts more gently but passes the effective range faster. **For the example motor it gives higher peaks than the linear ramp.**

![Phase currents and torque 2 s after the start command.](startwave)

## Influence of the initial angle

Table: Influence of the initial angle (ramp 10 s, J = 2 kg·m², limit 450 %) {tab:init}

| Initial angle | Highest RMS current | Time to 95 % speed | Result |
|---|---|---|---|
| 60° | 467 A | – | E06 after 0.08 s |
| 80° | 386 A | – | E06 after 0.08 s |
| 100° | 295 A | 2.9 s | started |
| 120° | 298 A | 4.3 s | started |

Above 100° the initial angle has little influence on the peak, because the motor starts to turn only when enough voltage is reached. It mainly adds time without movement.

## Influence of ramp time and inertia

![Highest RMS current and heating integral up to 95 % speed, against the ramp time. Overcurrent limit set to 600 % for this comparison. Points without a completed start show the values up to the trip.](rmap)

{fig:rmap} contains the most important practical result:

- **A longer ramp lowers the current and raises the heating.** With J = 2 kg·m², going from 5 s to 30 s lowers the peak from 4.9 to 3.1 times the rated current and raises the I²t value from 159 to 303 kA²s.
- **High inertia makes a short ramp useless.** The motor is still slow when the voltage is already full, and the current approaches that of a direct start. With J = 8 kg·m², ramps of 2, 5 and 10 s ended in a trip because the measuring range was exceeded (E14).
- With the usual limit of 450 %, ramps of 2 s and 5 s led to E06 at J = 2 kg·m², and the 10 s ramp led to E06 at J = 4 and J = 8 kg·m².

A constant load torque of 25 % or 50 % of the rated torque led to E06 after about 3.2 s with the 10 s ramp. With a limit of 300 % the square-law start failed after 2.1 s. Such starts need a longer ramp, a higher limit that the thyristors can really carry, or another type of drive.

## Recommended procedure for finding the settings

1. Enter the nameplate data. Take the overcurrent limit from the thyristor and fuse data, not from the wish for a successful start.
2. Begin with an initial angle of 120° and a ramp of 10 s, without load.
3. If the motor hums and does not turn for a long time, reduce the initial angle in steps of 5°.
4. If E06 appears, make the ramp **longer** first.
5. If the current stays high for long and E07 or E12 appears, the load is too heavy for this method, or the ramp too long.
6. Record current, start time and heatsink temperature for each change.

## Stop and faults

![Reaction to a stop command, to a sudden blocking of the rotor, and to two shorted thyristor pairs.](faults)

Table: Simulated reaction times {tab:react}

| Event | Gates off | Current zero | Remark |
|---|---|---|---|
| STOP, from the bus request | 13 ms | 20 ms | key debouncing adds about 20 to 25 ms |
| Failure of one mains phase | at the next expected edge, below 1 ms in this case | at once | at most 30 ms plus 1 ms |
| Loss of measured data | 352 ms | 357 ms | E04 |
| Blocked rotor | 78 ms | 47 ms (relay) | E06, highest instantaneous current 809 A |
| Two pairs shorted, after a stop | – | 3.04 s (relay) | E13 |

After a stop the thyristors conduct until the next current zero, as the theory requires.

The case of two shorted pairs shows a limit: because a stopping motor may still feed current, E13 waits 3 s after a stop before it trips.

# Limits and required measurements

## Open hardware questions

Table: Points that only the real device can answer {tab:open}

| Point | Reason |
|---|---|
| Gate drive: type of U19, value of C17, LED current and peak current of the optotriacs | not printed on the sheet |
| Direction of the LED of the heatsink optocoupler | drawn in a way that would prevent detection |
| Rating of the MTC300A modules, heatsink and fuses | manufacturer and full type unknown |
| Capacitors Cp8 to Cp15 | tolerance dominates the measuring error |
| Connection of N2 to N | decides whether the phase voltages are correct with an unequal supply |

## Losses of the thyristors

The conduction loss of one thyristor with threshold voltage $U_{T0}$ and slope resistance $r_T$ is

$$ P_T = U_{T0}\,I_{T(AV)} + r_T\,I_{T(RMS)}^2 $$ {eq:loss}

For full sine half waves of the line current $I$: $I_{T(AV)} = \sqrt{2}\,I/\pi = 0.45\,I$ and $I_{T(RMS)} = I/\sqrt{2}$. The junction temperature follows from the thermal resistances:

$$ T_j = T_a + 6\,P_T R_{th,ha} + P_T\left(R_{th,jc}+R_{th,ch}\right) $$ {eq:tj}

As an **example with assumed values** $U_{T0}$ = 0.85 V and $r_T$ = 1 mΩ: at 73.8 A each thyristor produces about 31 W, all six about 186 W. At 300 A it is about 160 W each. The real values must be taken from the data sheet. For the short start the transient thermal impedance $Z_{th}(t)$ replaces the static resistance.

## Measurements needed for a complete proof

1. Firing angle of all six events with an oscilloscope, at several angles and with both frequencies if used. Target: error below 1°.
2. Level of the gate outputs during power-up, reset and programming.
3. Current and voltage against a calibrated true-RMS instrument, for sine and chopped waveforms, 20 % to 400 % of the rated current.
4. Direct component of the phase currents during a complete start **without load** (section 5.4).
5. Reaction times of every fault of {tab:faults}, including the contactor.
6. Start current, start time, voltage dip and temperature with the real motor and load, repeated.
7. Worst-case stack use and duration of the interrupts.
8. Immunity against interference, insulation and heating according to the product standard [7].

## Further development

- **Current limiting:** hold the angle while the current is above a limit. All signals exist. It would solve most of the failed starts of section 11.3.
- **Soft stop:** a rising ramp of the angle, useful for pumps.
- **Pulse window based on the measured blocking signal** `Sig_x`, which would remove the remaining bistable range between 30° and φ.
- **Direct connection** between measurement and control processor.
- **Bypass contactor** with feedback, which would remove the losses in operation.

# Conclusion

The work shows that the given board can operate as a three-phase soft starter in simulation. Three shared gate lines are sufficient, provided that the gate window is matched to the lag of the current. The pulse-centre method removes the unknown threshold of the synchronisation from the firing angle. The true RMS value can be recovered from a smoothed signal; the accuracy is then set by a capacitor and not by the program.

The most valuable result of the simulation was a fault. The first firing scheduler passed all its tests, because these tests checked the rule that had been designed and not its effect on a motor. Only the coupling with a motor model showed that an unloaded motor received direct current. A test of an algorithm against its own specification does not replace a test against the physical system. The same holds for this simulation: it does not replace the measurements on the real device.

# References {-}

1. N. Mohan, T. M. Undeland, W. P. Robbins: *Power Electronics: Converters, Applications, and Design*. Wiley.
2. M. H. Rashid: *Power Electronics: Circuits, Devices and Applications*. Pearson. Chapter on AC voltage controllers.
3. P. C. Krause, O. Wasynczuk, S. D. Sudhoff, S. Pekarek: *Analysis of Electric Machinery and Drive Systems*. Wiley-IEEE Press.
4. G. Zenginobuz, I. Çadırcı, M. Ermiş, C. Barlak: Soft Starting of Large Induction Motors at Constant Current With Minimized Starting Torque Pulsations. *IEEE Transactions on Industry Applications*, 37 (5), 2001, pp. 1334–1347. doi:10.1109/28.952509
5. Performance optimization of induction motors during voltage-controlled soft starting. *IEEE Transactions on Energy Conversion*, 19 (2), 2004, pp. 278–288.
6. P. Koopman, T. Chakravarty: Cyclic Redundancy Code (CRC) Polynomial Selection for Embedded Networks. *International Conference on Dependable Systems and Networks*, 2004. doi:10.1109/DSN.2004.1311885
7. IEC 60947-4-2:2020 + AMD1:2024: Low-voltage switchgear and controlgear – Part 4-2: Contactors and motor-starters – Semiconductor motor controllers, starters and soft-starters.
8. IEC 60204-1:2016 + AMD1:2021: Safety of machinery – Electrical equipment of machines.
9. STMicroelectronics: RM0008, STM32F10xxx reference manual.
10. STMicroelectronics: STM32F103x8, STM32F103xB data sheet.
11. Arm: Cortex-M3 Technical Reference Manual.
12. FSD-REQ-001, revision 0.1: 40 kW Flexible Starting Device, System and software requirements specification. 24 December 2026.

*The existence and the main bibliographic data of [4] to [7] were checked in online catalogues in December 2026; the papers themselves were not read in full. Entries [1] to [3] and [8] to [11] were not checked for their current edition. Check all of them before citing.*

# Appendix A: Parameters {-}

"Confirm" means that an operator has to confirm the value on the machine before the first start. "Code" means that the access code is needed. The offered values are not recommendations.

{{params}}

# Appendix B: Pin assignment {-}

{{pins}}

# Appendix C: Message types {-}

{{msgs}}

{{layouts}}

# Appendix D: Reasons for refusing a start {-}

{{inhibits}}

# Appendix E: Files {-}

{{files}}

# Appendix F: Reproducing the results {-}

    pip install ziglang numpy matplotlib markdown latex2mathml pymupdf
    python docs/thesis/run_sim.py  build/thesis
    python docs/thesis/figures.py  build/thesis  docs/thesis/fig
    python docs/thesis/build.py

The first line needs an Internet connection. The last step uses the browser Microsoft Edge to create the PDF file. The jobs and their parameters are listed in `docs/thesis/jobs.txt`. Runs whose name begins with `old_` use the first version of the firing scheduler. The intermediate version of section 5.5, with the longer window only, is obtained with the compiler option `-DGS_FULL_X10=0u`.
