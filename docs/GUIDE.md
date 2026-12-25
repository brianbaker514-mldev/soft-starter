# Step-by-step guide: from the project folder to a running motor

Work through the stages in order. Do not start a stage before the one before it has passed.

| Stage | What you do | Mains? | Gate leads | Motor |
|---|---|---|---|---|
| 1 | Prepare the laptop | no | – | – |
| 2 | Compare the board with the schematics | no | off | off |
| 3 | Correct pins, build, program | no | off | off |
| 4 | Test display, keys, inputs | 12 V supply only | off | off |
| 5 | Test the gate signals at rest | 12 V supply only | off | off |
| 6 | Test sync, voltages, firing pulses | **yes, fused** | off | off |
| 7 | Test with a resistive load | **yes** | on | off |
| 8 | Test with a small motor | **yes** | on | small |
| 9 | 40 kW motor | **yes** | on | 40 kW |

> **DANGER.** Stages 6 to 9 have 380 V on the board, also on the optocoupler and transformer
> side. Only a qualified electrician may do them. Fit a main switch, SCR fuses and an
> emergency stop that disconnects the mains **without** using this electronics. The STOP key
> is not an emergency stop. Switch off, lock, wait and measure zero volts before touching anything.
> Never connect a normal earthed oscilloscope probe to a mains part; use a differential probe.
> SCRs leak: the motor terminals are live whenever mains is present, even with the motor stopped.

You need: Keil 5.28, an ST-Link or similar probe, a multimeter (true RMS), a two-channel
oscilloscope, a differential probe, a current clamp, a 12 V supply with current limit.

---

## Stage 1 – Prepare the laptop

1. On a PC with Internet: open the GitHub page, **Code > Download ZIP** (about 50 MB). Move the ZIP to the
   offline laptop, for example on a USB stick. Extract **all** of it (do not open files inside the ZIP) and
   move the folder to a short path, for example `C:\fsd`. Nothing else has to be downloaded; only Keil
   itself must already be installed.
2. If Keil does not know the STM32F103VB, double-click `keil\pack\Keil.STM32F1xx_DFP.2.3.0.pack`.
   If the pack does not install, check the file: `certutil -hashfile Keil.STM32F1xx_DFP.2.3.0.pack SHA256` must give
   `4acd9559ba647c8e3b7d9f5705aecba8a4059a26065d14f524bc0bbbdd73f50b`.
   Another result means that it was damaged while copying.
3. Open each project in `keil\` and press **F7**.

**Pass:** `0 Error(s)` for `fsd_control`, `fsd_measure` and `fsd_hmi`.

## Stage 2 – Compare the board with the schematics

Everything off. Open `hardware\FSD_schematics.pdf`, or `hardware\altium\FSD_MainBoard.PrjPcb`
and `FSD_Display.PrjPcb` in Altium Designer. They were redrawn from your photos.
**Red** = not readable or guessed, **green** = what the firmware does with the pin.

Use the continuity test of the multimeter, from the CPU pin number to the part.

| ✓ | Check | Where |
|---|---|---|
| ☐ | `Sync`, `Sig` and `Dri_signal` of A, B, C reach the right CPU pin and the same phase | Driver, Detecting |
| ☐ | **U19: which type is printed on the chip?** It must be 74HCT04 or 74HC04. With 74LS04 or 7404 the gates may stay on all the time | Driving circuit |
| ☐ | Value of C17, C21, C25 (not printed on the sheet). It delays the switching off | Driving circuit |
| ☐ | `DI_2`, `DI_3`: PC6 and PC8 (pins 63 and 65)? They have no function yet | Main CPU |
| ☐ | All three crystals are 8 MHz | all CPU sheets |
| ☐ | Display cable crosses pins 2 and 3 (pin 1 to 1, 2 to 3, 3 to 2, 4 to 4) | Main CPU, Display |
| ☐ | START goes to PE13 and STOP to PE9 | Display |
| ☐ | Heatsink optocoupler: which way round is its LED? (see stage 4, test 6) | Input-output |
| ☐ | Relay terminals: which are K12 and K14? | Input-output |
| ☐ | Is `N2` connected to `N`? | Analog |

Write the result on a print of the PDF. Do not go on with an open question about the gate drive.

## Stage 3 – Correct, build, program

1. Correct the pins. Main CPU: `measure\target\board_meas.h`. Driver and display:
   `target\main.c`, search for `PIN CHECK`.
2. The gate drive in `control\target\board_ctrl.h` is already set for the Driving circuit sheet: **pin LOW = SCR
   on** (`BOARD_GATE_ACTIVE_HIGH 0`), steady level (`BOARD_GATE_CARRIER_HZ 0`). Do not change it, unless
   stage 5 shows something else.
3. Leave `BOARD_HW_CONFIRMED` at **0** in both headers for now.
4. **Pull off all gate leads.** Supply 12 V, current limit about 0.5 A. Measure +5 V and +3.3 V on
   both boards.
5. In Keil: Options for Target > Debug: your probe, port **SW**. Then Flash > Download, one board
   after the other:

   | Project | Connector |
   |---|---|
   | `fsd_measure` | P1 on the main board |
   | `fsd_control` | P7 on the main board (name blurred; nets AX_SWDIO, AX_SWCLK) |
   | `fsd_hmi` | P1 on the display board |

**Pass:** the status LED of each CPU blinks slowly, about once per second.

### Optional: simulate first

`simulation/` has files for MATLAB (motor start), LTspice (circuits) and Proteus (the program with display and buttons).
See `simulation/README.md`. **Never program the Keil target Proteus into the board**: its safety lock is open.

## Stage 4 – Display, keys, inputs (12 V only)

| # | Do | Must happen |
|---|---|---|
| 1 | Look at the display | 软启动器, state 未就绪. The last line shows the blocking reasons one after another, among them 硬件未确认 |
| 2 | Press each button and compare with the panel below | ▲ ▼ move, 确认 opens, 返回 goes back. Print the labels only after tests 2, 4 and 7 have passed |
| 3 | Menu 10 系统信息 | three version numbers. `---` = that CPU does not answer |
| 4 | Press START on the main screen | 条件不满足, nothing starts |
| 5 | Unplug the display cable for 2 s | fault relay DO3 switches on; plug in again: it switches off |
| 6 | **Close one heatsink switch** (or bridge J1) | PD8 goes low, 散热器过热 appears, fan relay switches on |
| 7 | Hold STOP and press START | nothing starts |

Button panel, seen from the front (schematic name in brackets):

| | Left | Middle | Right |
|---|---|---|---|
| Top | 返回 back (SET) | ▲ (UP) | 确认 OK (YES) |
| Bottom | 启动 start, green (START) | ▼ (DOWN) | 停止 stop, red (STOP) |

If a button has the wrong function for its place, change its pin in `key_raw()` in
`hmi/target/main.c`. All screens with their buttons: `docs/display_screens.html`.

**Test 6 is important.** In the photo the optocoupler LED looks reversed. If nothing happens, the
device can never detect an overheated heatsink. Correct the circuit before stage 7 (`IMPROVEMENTS.md`, section 3.5).

## Stage 5 – Gate signals at rest (12 V only, gate leads off)

The optotriacs give no voltage by themselves, so measure on the low-voltage side, against GND:

| # | Do | Must happen |
|---|---|---|
| 1 | PE14, PE12, PE10 (`Dri_signal_A`, `B`, `C`) | **high**, about 3.3 V = SCR off |
| 2 | U19 pins 4, 8 and 12 | **high**, near 5 V = optocoupler LEDs dark |
| 3 | Voltage across R59, R74, R89 | 0 V = no LED current |
| 4 | Scope on U19 pins 4, 8, 12: switch the 12 V on and off ten times, press reset, program the CPU again | never low, not even for a short time at power-up |

**Pass:** all four. If one of the three U19 pins is low at rest, that SCR pair would be on: do not connect the gate leads.

Now, and only now, set `BOARD_HW_CONFIRMED` to **1** in **both** `board_ctrl.h` and
`board_meas.h`. Build and program **both** CPUs. 硬件未确认 disappears.
Repeat this stage once with the new program.

## Stage 6 – Mains sensing and firing pulses (mains on the control wires only)

Gate leads **off**, motor **off**. Connect L1, L2, L3 and N through **1 A fuses** to the sensing
terminals (UA, UB, UC, N, KA-, KB-, KC-). KA+, KB+, KC+ stay open. A low test voltage does not work: the sync
optocouplers have 120 kΩ in series and need the real mains voltage.

### 6a Settings

确认 = change and save, 返回 = back. The factory code is **0000**. All values shown as 未确认 must be
confirmed, even if the offered value is right. The offered values are **not** recommendations.

| Menu | Setting | Enter |
|---|---|---|
| 3 电机参数 | 额定电压, 额定电流, 额定频率 | from the motor nameplate |
| 4 启动设置 | 初始角度 | large = soft. Start with 120 |
| | 斜坡时间 | for example 10 s |
| | 完成电流 | start counts as finished below this % of rated current |
| | 最长启动, 重启间隔 | from the motor and SCR data. For stage 6 only, 重启间隔 may be 5 s |
| 6 保护设置 | 过流, 过载, 过压, 欠压, 不平衡 | from motor and SCR data, by the responsible engineer |
| | 外部联锁 | 开 only if DI_1 is wired |
| 7 控制设置 | 互感变比 | primary amperes per mA in the 1 kΩ resistor. 300 A/5 A and then 5 A/2.5 mA: 120.0 |
| | 访问密码 | your own code. Write it down |

### 6b Voltages, sync, pulses

| # | Do | Must happen |
|---|---|---|
| 1 | Menu 2 运行监测: compare UA, UB, UC with the multimeter (phase to N) | close; correct with 电压校准 (menu 7) |
| 2 | Remove the fuse of L1, then L2, then L3 | exactly the voltage of **that** phase drops. If another one drops, the ADC pins are exchanged |
| 3 | Read 频率 | 50.0 ± 0.1 Hz |
| 4 | Scope: Sync_A, Sync_B, Sync_C | about 10 ms high each, 120° (6.7 ms) apart, order A, B, C |
| 5 | Menu 6: set 管压检测 to **关**. Wait until 重启等待 has run down | state 就绪 |
| 6 | Press START, scope on Sync_A and gate A | first pulse at 120° (6.7 ms after the zero crossing), moving earlier during the ramp, two groups per period |
| 6a | Scope on PE14 and U19 pin 4 during the ramp | PE14 goes **low** for the firing window. U19 pin 4 follows down at once and comes up again later. **This delay must be below 0.5 ms**, also on pins 8 and 12 |
| 6b | Voltage across R59, R74, R89 while firing | about 0.5 to 1.2 V (5 to 12 mA of LED current) |
| 7 | Same for B and C | same picture, shifted by 120° each |
| 8 | Wait for the end of the ramp | trips with **E18** 未检测到电流 about 1 s later. This is correct: there is no motor |
| 9 | Start again, press STOP | pulses end at once |
| 10 | Start again, remove one sync fuse | pulses end within about 30 ms, fault E01 (or a voltage fault) |
| 11 | Constant angle error? | correct with 同步偏移 (menu 7) |
| 12 | Set 管压检测 back to **开** | required before stage 7 |

After every stop or fault the 重启间隔 must run down first. Reset a fault with 确认.

### 6c Current inputs

Pass a known current through each current transformer (or several turns of a smaller current).
Compare IA, IB, IC with the clamp meter; correct with 电流校准. Unplug each one: that phase must go to 0.

## Stage 7 – Resistive load

1. Mains off, locked, measured. Connect the gate leads. Make sure gate and cathode belong to
   the right SCR. Fit the SCR fuses.
2. Connect the main contactor to **K12 and K14** of DO1.
   **DO1 closes the contactor as soon as the device is healthy, not only after START.** It opens on
   every fault. This is intended: a shorted SCR cannot be switched off by its gate.
3. Connect KA+, KB+, KC+ to the **motor side** of the SCRs. Connect the mains-side sensing
   wires (KA-, KB-, KC-, UA, UB, UC) **before** the contactor. After it, the
   device loses its sync with every fault, and faults such as E01 cannot be reset.
4. Load: three equal heaters in star, at least 500 W per phase. Bulbs alone draw too little
   current to keep a large SCR conducting.
5. Lower 额定电流 for this test, so that the heater current is more than 5 % of it.
   The smallest value is 5.0 A.

| Do | Must happen |
|---|---|
| Mains on, no start | heaters stay cold. If one gets warm: **mains off**, SCR shorted or gate active |
| START | voltage rises smoothly in all three phases, no flicker, no jump |
| Scope with differential probe across each heater | positive and negative half waves equal, all phases equal |
| STOP | heaters off, state goes to 就绪 after the restart delay |

The heater current does not fall like a motor current. If it is above 完成电流, the device stays in
斜坡完成 and trips with E12. That is normal in this test.

## Stage 8 – Small motor (for example 3 to 7.5 kW), no load

1. Enter the data of **this** motor. Set 重启间隔 back to a value that suits the SCRs. Then test, in this order:
2. START: smooth start, state 运行 at the end, currents of the phases nearly equal.
   Watch one phase current with an AC/DC current clamp on the oscilloscope for the whole start,
   also after the ramp: positive and negative half waves must be equally high. If only one
   direction flows, press STOP: the motor is getting direct current (thesis, section 5.4).
3. STOP: the motor runs out freely (there is no soft stop).
4. Measure the time from emergency stop to motor off.
5. Test the protection on purpose:

| Test | Must happen |
|---|---|
| Set 过流保护 to its lowest value and start | E06, contactor opens |
| Unplug the display cable while running | motor off within about 0.5 s, contactor opens |
| Close a heatsink switch while running | E11 |
| Remove one mains fuse while running (switch, not by hand) | E01, E08, E10 or E17 |
| Exchange two mains phases (mains off) | 相序错误, no start |
| Switch the 12 V off and on while running | motor stops and does **not** start again by itself |

Restore all settings afterwards.

## Stage 9 – 40 kW motor

1. A responsible engineer checks the SCR module (MTC300A), heatsink, fuses, contactor and cable for
   the **starting** current and duration, not only for the rated current. This project does not
   prove that they are sufficient.
2. Enter the 40 kW data in all menus and check every setting again.
3. First start uncoupled, then with light load, then full load. Record the start current, the
   start time and the heatsink temperature.
4. Wait for the heatsink to cool between starts. Set 重启间隔 accordingly.

---

# Troubleshooting

**First rule: if something burns, smells, hums loudly or a motor turns without a start command,
switch the mains off. Do not try the keys.**

## A test did not pass: what now?

1. **STOP, then mains off**, lock, wait, measure zero volts. Take the gate leads off again if they are connected.
2. Write down the E-code, the last line of the main screen and the stage and test number.
3. Find the test in the tables below. Change **one** thing only.
4. Repeat the failed test, then the whole stage. After a change to pins, polarity or wiring, go back to stage 5.
5. Never continue with a failed test, and never switch a protection off to make a test pass.
   (The only exception is 管压检测 during stage 6.)

| You changed | Program again |
|---|---|
| `control/` or `board_ctrl.h` | `fsd_control` |
| `measure/` or `board_meas.h` | `fsd_measure` |
| `hmi/` or `board_hmi.h` | `fsd_hmi` |
| `common/` | all three |

### Stage 4 (display, keys, inputs)

| What you see | Likely cause | Do |
|---|---|---|
| A button does the wrong thing | the button is on another CPU pin | comment above `key_raw()` in `hmi/target/main.c`. Keep the pin, exchange only the `KEY_` name. Check START and STOP first |
| A button does nothing | wrong pin, or no 3.3 V pull-up | measure the pin: about 3.3 V released, 0 V pressed |
| J1 bridged, but no 散热器过热 | LED inside optocoupler U15 reversed | it must be +5V – R47 – U15 pin 1, and U15 pin 2 – `PI_Heat`. Measure between pins 1 and 2: about 1.2 V with J1 bridged. A negative voltage means reversed. Correct the board |
| 散热器过热 all the time | normally-closed switches, or a short to GND | unplug J1, J2, J3 one by one. The switches must be normally open |
| 外部联锁断开 although the contact is closed | `DI_1` is not wired correctly | contact between P3 pin 1 and P3 pin 6 (+12 V). PD15 (chip pin 62) must go low |

### Stage 5 (gate signals at rest)

| What you see | Likely cause | Do |
|---|---|---|
| PE14, PE12, PE10 low at rest | old program, or wrong polarity setting | `BOARD_GATE_ACTIVE_HIGH` must be 0. Program the present `fsd_control`. **Do not connect the gate leads** |
| CPU pins high, but U19 pins 4, 8, 12 low | U19 is a TTL type (74LS04, 7404), so 10 kΩ cannot pull its input low | fit a 74HCT04 |
| Short low pulse at power-up | +5 V is there before +3.3 V, so the pull-ups (R55, R70, R85) come too late | compare +5 V and +3.3 V on the scope. Do not connect the gate leads before this is solved |
| The three gate outputs behave differently | wiring or a defective channel | compare the channels part by part |

### Stage 6 (mains sensing and firing pulses)

| What you see | Likely cause | Do |
|---|---|---|
| UA, UB, UC all wrong by the same percentage | tolerance | 电压校准. It works for all voltages together |
| Only one voltage wrong | its resistors, transformer, rectifier or capacitor | compare with a good channel on the Analog input sheet |
| UA, UB, UC unequal, but the multimeter shows equal | `N2` not connected to `N`, or a tolerance | mains off: continuity from `COM_Voltage1` pin 1 (`N`) to PT1 pin 2 (`N2`) |
| Removing one fuse changes the wrong voltage | wires or ADC pins exchanged | UA = chip pin 24, UB = 23, UC = 18. Check the wires at `COM_Voltage1`, then `board_meas.h` |
| One Sync signal is missing | its fuse, N, or the 120 kΩ resistor | compare the three channels on the Detecting sheet |
| Sync is high in the negative half wave | inverted circuit | `BOARD_SYNC_ACTIVE_HIGH` in `board_ctrl.h` |
| 就绪 never appears | see the last line of the main screen | table "The motor does not start" below |
| Pulses at the CPU pin, none at U19 pin 4 | +5 V missing at U19, or U19 defective | check U19 pins 14 (+5 V) and 7 (GND) |
| U19 pin 4 goes low, but less than 0.5 V across R59 | too little LED current: three LEDs in series leave only about 1.5 V for R59 | measure +5 V. Then compare the current with the data sheet of the MOC3052 |
| U19 pin 4 comes up more than 0.5 ms late | C17, C21, C25 too large | fit 10 nF. Never raise the 120° limit of 初始角度 with a long delay: the start would jump to full voltage |
| Pulses with the right shape on the wrong phase | `Dri_signal` or `Sync` exchanged | PE14 = A, PE12 = B, PE10 = C. Correct the wiring. Do not go on to stage 7 |

### Stage 7 (resistive load)

| What you see | Likely cause | Do |
|---|---|---|
| Heater warm **without START** | SCR shorted or gate active | **mains off**. Measure the SCR, repeat stage 5 |
| Contactor closes before START | intended | DO1 closes it when the device is healthy |
| Contactor never closes | wrong relay terminals, or not healthy | with the 12 V off, find K12 and K14: see the questions below |
| Contactor closed at rest, opens when the device is healthy | wired to K11 instead of K14 | **mains off**, correct the wiring |
| Only positive or only negative half waves | one SCR of the pair does not fire | gate and cathode lead of that SCR, its gate driver output |
| Flicker, half waves missing now and then | current too small to hold the SCR, or gate pulse too weak | larger heaters. Then check the gate current against the SCR data sheet |
| Voltage jumps instead of rising | sync and gate belong to different phases | mains off, repeat stage 6b tests 6 and 7 |
| A fuse blows | short circuit, or a shorted SCR | do not simply replace it. Measure all six SCRs and the wiring first |

### Stages 8 and 9 (motor)

| What you see | Likely cause | Do |
|---|---|---|
| Motor starts **as soon as the contactor closes** | gate polarity wrong, or two shorted SCRs | **mains off at the main switch.** The STOP key does not help here. Back to stage 5 |
| Current flows in one direction only, humming, E17 near the end of the ramp | old version of `fsd_control`, or an SCR that does not fire | build and program the present `fsd_control`. If it stays: check the gate leads |
| E06 during the start, motor turns freely | ramp too short for the load | make 斜坡时间 longer first |
| E06 at once | short circuit, blocked motor, wrong 互感变比, 初始角度 too small | mains off, check in this order |
| E14 at a very high current | the current input is at its limit (about 440 A) | treat it like E06 |
| E12, motor is already at full speed | 完成电流 too low | compare it with the current of the running motor |
| E12 or E07, motor stays slow | load too heavy for a soft start | less load. A larger current limit only if the SCR and fuse data allow it |
| E10 or lights dim during the start | weak mains | longer ramp. Check cable and transformer |
| Motor does not stop with STOP | shorted SCR, or gate active | **main switch off**. E13 may appear only after about 3 s |

## Keil and programming

| Problem | Do |
|---|---|
| Device not found, or pack missing | install the pack in `keil\pack`, or select STM32F103VB in Options > Device |
| `Default Compiler Version 5 not available` | ARM Compiler 5 is missing. Look under Project > Manage > Project Items > Folders/Extensions |
| `cannot open source input file` | copy the whole folder, not only `keil`. Use a short path |
| Error L6050U (code size) | the free Keil limits a program to 32 KB. Use the Release target |
| No target connected | port on **SW**, check SWDIO, SWCLK, GND and 3.3 V. Hold reset while you click Download |
| `Flash Download failed` | Options > Debug > Settings > Flash Download: add *STM32F10x Med-density Flash*, 0x08000000, 128 KB |
| Settings are gone after programming | *Erase Full Chip* was selected. Use *Erase Sectors* |

## Display and communication

| Problem | Likely cause |
|---|---|
| LED of a CPU stays dark | no 3.3 V, or the crystal does not start (the CPU then restarts again and again), or wrong LED pin |
| LED of the control CPU blinks fast | it is in fault. Read the fault on the display |
| Display empty, backlight on | contrast (R1), -10 V missing, `LCD_CS_ACTIVE_HIGH` wrong |
| Left and right half exchanged | `LCD_SWAP_HALVES 1` in `board_hmi.h` |
| Garbage on the display | order of D0 to D7, or RS and E exchanged |
| 通讯中断, all values `---` | cable not crossed (pins 2 and 3), wrong baud rate because the crystal is not 8 MHz, control CPU not programmed |
| Only the measured values are `---` | Main CPU not programmed or not answering: see menu 10 |
| 无应答 未确认 | the command was not answered. Check the state before you press again |
| 密码错误 | wrong code. A forgotten code: erase the full chip of the control CPU and enter all settings again |

## The motor does not start: reason in the last line of the main screen

| Display | Meaning | Do |
|---|---|---|
| 硬件未确认 | safety lock | `BOARD_HW_CONFIRMED` must be 1 in **both** headers; program both CPUs |
| 参数未确认 | a setting was never confirmed | look in menus 3, 4, 6, 7 for 未确认 |
| 配置错误 | settings contradict each other | 初始角度 larger than 结束角度, 最长启动 longer than 斜坡时间, 完成电流 smaller than 过流保护 |
| 通讯中断 | no contact between the CPUs | see above |
| 测量无效 | no valid measurement, or input at its limit | wait 1 s; check the Main CPU and the current inputs |
| 无同步信号 | a sync signal is missing | fuses, N, KA- to KC-; scope on Sync_A, B, C |
| 相序错误 | phases not in the order A, B, C | exchange two mains phases (mains off) |
| 频率异常 | more than 5 % from the rated frequency | 额定频率 50 or 60 |
| 电压异常 | a phase voltage is outside the limits | measure; check 额定电压, 电压校准, ADC pins |
| 散热器过热 | heatsink switch closed | let it cool; switches must be normally open |
| 外部联锁断开 | DI_1 is open | close the contact, or switch 外部联锁 off if it is not used |
| 可控硅或电机 | no voltage across an SCR pair | motor lead open, SCR shorted, or Sig_x never goes low (see below) |
| 电机过热 | calculated motor temperature too high | wait. After a power-up the program assumes a warm motor |
| 重启等待 | restart delay | wait for the countdown |

## Faults (E-codes)

Read the code, find the cause, **then** reset with 确认. 条件不满足 means that the cause is still there.

| Code | Display | Look at |
|---|---|---|
| E01 | 同步信号丢失 | mains phase, N, sync wires, loose terminal |
| E02 | 相序错误 | phase order |
| E03 | 频率异常 | generator supply, wrong 额定频率 |
| E04 | 测量数据丢失 | Main CPU, display cable, interference |
| E05 | 通讯中断 | display cable: keep it short, away from motor cables, shielded |
| E06 | 过电流 | blocked motor, short circuit, ramp too short, wrong 互感变比. If it comes during the start and the motor turns freely: first make 斜坡时间 **longer**. Raise 过流保护 only if the SCR and fuse data allow it |
| E07 | 电机过载 | load, 额定电流, 过载等级 |
| E08 | 缺相 | fuse, contactor contact, open motor lead, SCR that does not fire |
| E09, E10 | 过电压, 欠电压 | mains; a weak supply drops during the start |
| E11 | 散热器过热 | fan, dirt, too many starts |
| E12 | 启动超时 | load too heavy, 初始角度 too large, 完成电流 too low, 最长启动 too short |
| E13 | 可控硅短路 | current with the gates off. **Mains off**, measure the SCR |
| E14 | 传感器故障 | ADC input above 3.3 V, 互感变比 or resistor wrong |
| E15 | 配置错误 | settings contradict each other: see 配置错误 above |
| E16 | 外部联锁断开 | contact at DI_1 |
| E17 | 电流不平衡 | one SCR of a pair does not fire, motor winding |
| E18 | 未检测到电流 | contactor open, motor not connected, current transformer not connected |
| E19 | 接触器故障 | only with PROPOSED 3: contactor welded or not closed, emergency stop pressed |
| E20 | 硬件保护动作 | only with PROPOSED 2: current above about 640 A peak, Main CPU stopped, wire of `TRIP_N` broken |

## Wrong behaviour without a fault code

| Problem | Likely cause | Do |
|---|---|---|
| Motor hums or turns **without START** | gate polarity wrong, or SCR shorted | **mains off**, back to stage 5, measure the SCR |
| Motor hums at START, does not turn | 初始角度 too large, a phase missing | reduce the angle in steps of 5 |
| Motor jerks at START | 初始角度 too small | increase it, or use the S curve |
| Motor vibrates, uneven phases | sync and gate of different phases exchanged, one SCR not firing | mains off, back to stage 6b tests 6 and 7 |
| Current reads 10 to 14 % wrong and changes with the angle | the 10 µF capacitors Cp8 to Cp15 differ from their value | fit 10 nF **and** change R100, R102, R106 to 470 Ω, then 滤波常数 0 and 互感变比 255.3. Never the capacitors alone: the start would trip with E14 |
| 可控硅或电机 although all is connected | too little current in the Sig optocouplers | raise R62, R77, R92 to about 10 kΩ. Do not simply switch 管压检测 off |
| The fault cannot be reset, contactor open | sensing wires are behind the contactor | see stage 7 step 3. To continue, switch the 12 V off and on |
| A CPU restarts by itself | interference, supply | menu 10, 复位原因: `WDG` = program hung, `POWER` = supply dropped |

## After successful tests

The device still has weak points that no test shows. `IMPROVEMENTS.md` lists them, with the parts, values and pins to change.
The new circuits are drawn on pages 8 and 9 of `hardware/FSD_schematics.pdf`. Their code is already in the project, switched off
with `//`: see Part 5 of `IMPROVEMENTS.md`.

## Change characters and texts

Use the program `tools/letter_editor.html`. Double-click it: it opens in Edge or Chrome and needs no Internet.
All characters and texts of the display are in two files: `hmi/core/ui_assets.c` and `hmi/core/ui_assets.h`.
**Copy both files to another folder first**, so that you can go back.

### Open the project

Click **Open ui_assets.c and ui_assets.h** and select **both** files together (hold Ctrl).

### Change an existing character

1. Click the character in the list, or type it into the field.
2. Draw in the 12 × 12 grid: a click sets or clears a dot. The hex code changes at the same time.
3. Click **Put character into the project**.

### Add a new character

1. Type the new character, for example 泵.
2. For a first picture choose a font and click **Draft from font**, then correct it by hand. Or draw it yourself.
   - **Font:** choose from the list, or type the name of any font on the PC. **Font file…** opens a `.ttf` or `.otf` file.
   - **Size** and **Thin – thick** change the picture at once. **Undo** brings the old one back.
   - SimSun at size 12 is the clearest: it has special pictures for this size. Other fonts need more correction.

   Leave the last column on
   the right and the last row at the bottom empty if possible, so that characters do not touch.
3. Click **Put character into the project**. The program finds the right place in the file by itself.

A new character is only visible if a text uses it.

### Change a text

1. Find the text in the table and type the new one.
2. Red means: too wide, or a character is missing. The button **Draw …** opens the missing one.
   The display is 128 dots wide: a Chinese character needs 12, a letter or digit 6.
3. Check the line in the LCD preview.

### Save, compile, program

1. Click **Save ui_assets.c** and **Save ui_assets.h**. They go to the download folder. If the browser names one `ui_assets (1).c`, rename it to `ui_assets.c`.
2. Copy both files to `hmi/core/` and replace the old ones.
3. Open `keil/fsd_hmi`, press F7 and program **only the display CPU**. The other two CPUs do not change.
4. Check the changed screens with the 12 V supply only.

### Without the program

A character is 12 numbers, one for each column from left to right. In each number bit 0 (value 1) is the **top** dot and
bit 11 (0x800) the bottom dot. For a new Chinese character do all three steps:

1. In `ui_assets.h` increase `UI_WIDE_COUNT` by 1.
2. In `g_wide_code` insert its Unicode number (泵 = 0x6CF5). The list **must stay sorted**, otherwise characters are not found.
3. In `g_wide_glyph` insert the 12 numbers at the **same position**.

### Good to know

- `tools/gen_ui_assets.py` writes both files new from `tools/ui_strings.txt` and removes your drawings. After using the letter
  editor do not run it.
- An additional text on a screen (not a changed one) also needs program code in `hmi/core/ui.c`.
- Exchanging the texts of START and STOP or of a fault does not change the function, only the display. A wrong fault text is dangerous.

## Questions

**Why is 初始角度 limited to 120°?** The gate drive switches off late (10 kΩ with C17). In the simulation a delay of
1 ms at 130° to 140° gave full voltage at once. 120° stayed correct with delays up to 1.5 ms.

**Are the EEPROM (I2C) and the RS-485 chip used?** Both are connected to the CPU, but the program does not use them
yet. The settings are stored in the flash memory of the control CPU.

**Can I just change the gate polarity later if it is wrong?** The change takes one line, but it must be
tested **before** the gate leads are connected. With the wrong value "off" means "on": the motor can start
at full voltage as soon as the contactor closes, and neither STOP nor `BOARD_HW_CONFIRMED` prevents it.

**Where are K11, K12 and K14, and how do I find them on terminal P2?** They are the contacts of relay RLY1
(DO1). 12 V and mains off. Measure from the relay pins to P2: relay pin 2 = K12 (common), pin 4 = K14 (closes when
the relay is on), pin 3 = K11 (opens when the relay is on). At rest K12–K11 beeps and K12–K14 does not.
The names at RLY1 are partly guessed, so trust the measurement and not the name.

**What are `N` and `N2`?** `N` is the mains neutral terminal. `N2` is the common point of the voltage
transformers PT1 to PT3. They should be connected. If not, the phase voltages are only right while all three
mains voltages are equal.

**Where is the optocoupler LED that I must check?** Inside the chip U15 (PC817) on the Input-output sheet. It is not visible.

**What are the digital inputs for?** `DI_1` = external interlock, only active if 外部联锁 is 开. `DI_2` to
`DI_5` are read but have no function yet. None of them is an emergency stop.

**What do the LEDs D1, D2, D3 show?** D1 on the display board: the program runs. D2 and D3 on the main
board: RS-485 receive and transmit. RS-485 is not used, so ignore them.

**How do I know that a CPU has the present program?** Menu 10 shows 1.0 for older copies too.
If you are not sure, build and program all three CPUs again. The settings remain if *Erase Sectors* is selected.

**Do I lose my settings when I change a `#define`?** No, with *Erase Sectors*. With *Erase Full Chip* on the
control CPU, all settings must be entered again.

**May I stop with a breakpoint while the motor runs?** No. The gates can stay on. Debug only with the
mains off.

**How do I measure an SCR?** Mains off, gate and cables removed. A to K must be more than about
100 kΩ in both directions, gate to cathode about 10 to 50 Ω. Near 0 Ω from A to K = shorted.

**Can I use the device without the display?** No. The display board is the master of the
communication. Without it the motor stops.

**Can I go back to a safe program?** Set `BOARD_HW_CONFIRMED` to 0 in both headers and program both CPUs.
No start is possible then. This does not protect against a wrong gate polarity.

**What should I write down when I need help?** The E-code, the state before it, menu 2 values,
menu 8 history, menu 10 (versions and reset reason), a scope picture of Sync_A with gate A, and
what was changed last.
