# Homework 3 — Reference Answers

> 使用说明：英文参考答案结合 Lab 3 代码及 `lab/lab4_files` 中的完整 Lab 4 材料重写，更新于 2026-10-28。第 7 题已填入真实 perf 数据；第 8–10 题结合延迟、调度记录和 v5 讲义。第 9 题未找到课堂“四项内核功能”的原始分类，选取 process management 和 memory management，提交前请核对课堂命名。

## 1. Continuous-rotation servo versus DC motor

A continuous-rotation servo combines a DC motor, a gearbox, and an internal control/driver circuit in one package. It normally has power, ground, and a control-signal wire. A typical hobby servo accepts pulses repeated approximately every 20 ms: a pulse near 1.5 ms commands stop, while shorter and longer pulses command opposite directions and different speeds. Exact endpoints and the neutral setting depend on the servo and its calibration. Unlike a positional servo, a continuous-rotation servo does not interpret the command as a target angle.

A bare brushed DC motor normally has two power terminals. Reversing the applied voltage reverses its direction, and PWM applied through a power driver adjusts its average drive and approximately its speed. Actual speed also depends on supply voltage and mechanical load.

For our Lab 3 DC motors, the additional component is a **motor driver, specifically the TB6612FNG dual H-bridge**. It supplies motor current and switches motor polarity under the Pi's low-current GPIO control. A GPIO cannot directly power a motor. The two H-bridge channels let us control the two wheels independently.

An external H-bridge is normally unnecessary for a continuous-rotation servo because its driver is already inside the servo. It still needs a suitable motor power supply and a common signal ground. Its built-in electronics do not imply accurate wheel-position or distance feedback; external sensing is needed for accurate robot motion.

**Lab connection:** `motor_control.py` uses AIN1/AIN2 for direction and 50 Hz PWM for speed. Its 50% and 100% duty settings are DC motor drive commands, not servo-style 1–2 ms position/speed command pulses.

## 2. Power supplies and common ground

Use a dedicated motor supply and a stable supply for the Raspberry Pi. In Lab 3, the motors are tested from a **6 V bench supply**; an appropriately rated battery can replace it for mobile operation. Power the Pi through its normal power connector from a regulated **5 V supply or suitable USB power bank**. Power the driver's logic input, VCC, from the Pi's **3.3 V** rail, and power its motor input, VM, from the motor supply.

```text
   Regulated 5 V supply / USB power bank
             + --------------------> Pi power connector
             - --------------------> Pi GND ----+
                                                |
   Raspberry Pi                                 |
       3.3 V ---------------------> VCC          |
       3.3 V ---------------------> STBY         |
                                  +-------------|-----+
   Separate 6 V motor supply      |  TB6612FNG   |     |
       + ------------------------>| VM          |     |
       - ------------------+----->| GND / PGND <-+     |
                           |      |                   |
                  COMMON GROUND   | AO1 ----(left)--- AO2
                                  | BO1 ----(right)-- BO2
                                  +-------------------+
```

The motors connect **between the two outputs of each H-bridge**, not from an output to ground. The driver reverses the voltage across each motor.

All supply grounds and driver grounds must be connected so that the driver interprets the GPIO voltages relative to the same reference. Keep high-current motor return wiring short and route it directly to the motor supply return, rather than through the Pi's ground wiring. Add/retain local driver supply decoupling and adequate bulk capacitance on the motor rail. Select the supply and driver for startup/stall current as well as normal running current.

Separate power paths reduce motor-induced voltage drops and noise that could reset the Pi. Do not join the 6 V motor positive rail to the Pi's 5 V or 3.3 V rails. A single battery with separate suitable regulation is another possible design, but the two-supply arrangement matches the lab. Common ground means this circuit is **not galvanically isolated**.

## 3. Motor-control signals and resistors

Keep the power and ground wiring from Question 2 and add the following signals. These are **BCM GPIO numbers**, matching our actual `two_wheel.py`; the lecture/lab example initially used GPIO26 for PWM, whereas our final left PWM uses GPIO4.

```text
   Raspberry Pi                      TB6612FNG

   GPIO5  --------[1 kΩ]------------> AIN1
   GPIO6  --------[1 kΩ]------------> AIN2
   GPIO4  ----+---[1 kΩ]------------> PWMA
              |
              +---[1 kΩ]---|>|------ GND
                          LED A

   GPIO20 --------[1 kΩ]------------> BIN1
   GPIO21 --------[1 kΩ]------------> BIN2
   GPIO16 ----+---[1 kΩ]------------> PWMB
              |
              +---[1 kΩ]---|>|------ GND
                          LED B (optional)

   3.3 V --------------------------> VCC
   3.3 V --------------------------> STBY (lab connection)
   GND ----------------------------> GND / PGND
   Motor supply +6 V --------------> VM

   AO1 -----------(left motor)------- AO2
   BO1 -----------(right motor)------ BO2
```

The six **1 kΩ series resistors** protect the GPIO control lines by limiting current during accidental shorts or conflicting drive. Lab 3, pages 8–10, explicitly calls for these resistors. Each indicator LED needs its **own series current-limiting resistor**; it is a separate branch, not an LED placed in series with the driver's PWM input. These resistors are not motor power resistors or substitutes for correct 3.3 V logic levels.

With STBY high, the relevant control states are:

| IN1 | IN2 | PWM | H-bridge behavior |
|---|---|---|---|
| 1 | 0 | 1 | Drive in one direction |
| 0 | 1 | 1 | Drive in the opposite direction |
| 0 | 0 | 1 | Stop with high-impedance outputs; motor coasts |
| 1 | 1 | Either | Short brake |
| Either | Either | 0 | Short brake |

STBY low disables the outputs into high impedance. CW/CCW labels depend on the motor lead orientation. For a direction command, PWM switches between drive and brake; a larger duty cycle generally produces greater speed, but 50% duty does not guarantee exactly half the shaft speed. These modes follow the [Toshiba TB6612FNG datasheet](https://cdn.sparkfun.com/assets/0/1/b/b/3/TB6612FNG.pdf).

Our `two_wheel.py` first sets PWM to zero, waits 20 ms before applying a direction command, then restores duty. This avoids an immediate powered reversal, although a fixed 20 ms interval is not a guarantee that the wheel has stopped. Its explicit `STOP` state uses IN1=IN2=0 and PWM=100%, which is **coast**, not active braking. A more robust design can control STBY from a spare GPIO with a defined low state during startup, instead of permanently tying it high.

## 4. Traveling straight for a specified distance

One practical method is **closed-loop wheel-encoder control**. Add an encoder to each wheel or motor shaft, measure how far each wheel has traveled, and independently adjust left/right PWM to keep their forward distances and velocities equal.

Let the effective wheel diameters be \(D_L,D_R\), encoder counts per wheel revolution be \(N_L,N_R\), and accumulated forward counts be \(n_L,n_R\). Include the gearbox ratio and encoder decoding convention in \(N\). Then:

\[
s_L=\frac{n_L\pi D_L}{N_L},\qquad
s_R=\frac{n_R\pi D_R}{N_R},\qquad
s=\frac{s_L+s_R}{2}.
\]

Use the mismatch \(e=s_L-s_R\) as a steering correction. If the left wheel advances too far, reduce its PWM and/or increase the right wheel's PWM, subject to safe limits. Slow down near the target distance and stop when the measured travel reaches the target. Calibrate the effective wheel diameters and account for braking/coasting distance.

**Connection to our lab:** `run_test.py` uses timed, open-loop maneuvers, including a two-second forward segment. Calibrating speed and using \(T=d/v\) is a simple approximation, but equal duty cycles do not ensure equal wheel speeds: motor differences, battery discharge, friction, and load cause drift. The program also defines `L_FWD='CW'` and `R_FWD='CCW'` because the two motors are mounted in opposite orientations.

Physical safety still matters on a straight path:

- Detect obstacles with a range sensor or bumper and stop before collision.
- Detect table edges or stairs with downward-facing sensors; a straight path can still lead off a bench.
- Provide an accessible emergency stop, a timeout/watchdog, and a way to disable motor power if software stops responding.
- Limit speed and acceleration, allow stopping distance, secure the batteries and wires, and test initially with the wheels lifted.

Wheel encoders cannot fully detect tire slip. An IMU or external position reference can improve heading/distance accuracy. Obstacle avoidance and emergency stopping should override the distance command.

## 5. Why the event-keyed dictionary is unsuitable for a history log

The main flaw is that **dictionary keys must be unique, but log events can repeat**. A sequence such as `STOP → CW → STOP` contains two distinct stop events. Storing both under the key `'stop'` overwrites the earlier record. Mapping each event type to a fixed coordinate also describes a screen layout rather than a chronological event history, and provides no timestamp.

This is not mainly an ordering problem: modern Python dictionaries preserve insertion order, but they still cannot store multiple entries with the same key. Also, the names in the question should be quoted if they are intended as string keys rather than defined variables.

A suitable correction is to use a list or bounded `deque` of event records, then determine coordinates from each record's position in the history:

```python
from collections import deque
from time import monotonic

left_log = deque(maxlen=3)
t0 = monotonic()

def record_left(event):
    left_log.appendleft((event, monotonic() - t0))

record_left("stop")
record_left("clockwise")
record_left("stop")

for row, (event, elapsed) in enumerate(left_log):
    position = (80, 140 + 20 * row)
    # Render event and elapsed at position using pygame.
```

Both stop occurrences are retained, and the newest event appears first. This is the same basic approach used in our `week2/rolling_control.py`: it maintains a separate `deque(maxlen=3)` for each wheel and stores `(direction, elapsed_time)` tuples. A dictionary remains useful for mapping wheel names to their deques, or event codes to display labels.

## 6. Two requirements of a real-time application

1. **Logical/functional correctness:** the application must compute the correct result or perform the correct action.
2. **Temporal correctness:** it must produce that result or action within the required timing constraint, especially its deadline.

For example, the robot must issue the correct stop command and issue it early enough to prevent a collision. A correct command delivered too late is a real-time failure. Hard real-time systems require justified worst-case timing bounds; a low average execution time alone is insufficient.

## 7. Why sorting before scanning can make the program faster

The main explanation is **branch prediction**, rather than source-code length. Our `sort_v1.c` generates 32,768 integers in the range 0–255, then scans the array 20,000 times with:

```c
if (data[c] >= 128)
    sum += data[c];
```

For randomly ordered data, the condition's outcomes vary irregularly. When compiled as a conditional branch, this makes prediction difficult. A misprediction forces the processor to discard speculative work and redirect instruction execution, costing cycles.

After an ascending sort, the condition is false for a contiguous block of values below 128 and true for the remaining block. Each scan therefore has a much more predictable branch-outcome pattern. The scans examine the same number of elements, but waste fewer cycles recovering from incorrect predictions.

The source performs \(32768\times20000=655{,}360{,}000\) element visits. Sorting happens only once, so even when its cost is included, savings over many repeated scans can outweigh that initial cost. Both versions scan contiguous array addresses; sorting the *values* does not by itself make the address sequence more sequential.

### Measured Lab 4 results

The following values come from the four saved `perf` reports in `lab/lab4_files/lab4_files_f26/c_tests/`. Stock/RT labels follow the report filenames. Each column is a recorded run, not an average of repeated trials. Hardware counters are reported with the `:u` modifier, meaning user-space events.

| Measurement | Stock: unsorted | Stock: sorted | RT: unsorted | RT: sorted |
|---|---:|---:|---:|---:|
| Whole-program elapsed time (s) | 9.371456111 | 4.049361450 | 9.425719528 | 4.097314502 |
| Instructions (`instructions:u`) | 10,172,613,968 | 10,190,557,088 | 10,172,614,000 | 10,190,557,059 |
| CPU cycles (`cycles:u`) | 14,022,245,181 | 6,056,374,920 | 14,029,546,786 | 6,099,413,761 |
| Branch misses (`branch-misses:u`) | 327,624,665 | 373,710 | 327,769,236 | 374,430 |
| Instructions per cycle (perf rounded) | 0.73 | 1.68 | 0.73 | 1.67 |

Sources: [stock unsorted](../lab/lab4_files/lab4_files_f26/c_tests/perf_stock_unsorted.txt), [stock sorted](../lab/lab4_files/lab4_files_f26/c_tests/perf_stock_sorted.txt), [RT unsorted](../lab/lab4_files/lab4_files_f26/c_tests/perf_rt_unsorted.txt), and [RT sorted](../lab/lab4_files/lab4_files_f26/c_tests/perf_rt_sorted.txt).

For the stock-kernel runs:

```text
Speedup = 9.371456111 / 4.049361450 = 2.3143 times
Branch-miss count reduction = (1 - 373710 / 327624665) × 100 = 99.8859%
Instruction-count increase = (10190557088 / 10172613968 - 1) × 100 = 0.1764%
Cycle-count reduction = (1 - 6056374920 / 14022245181) × 100 = 56.8088%
```

Thus, although the sorted program executed about **0.18% more instructions**, it needed about **56.81% fewer cycles** and ran **2.31 times faster**. The large drop in branch misses and increase in instructions per cycle strongly support the branch-prediction explanation. The RT runs show essentially the same pattern: **2.30 times faster**, with a **99.8858% reduction in branch-miss count**. Sorting's benefit appears under both kernels; these single runs do not establish a statistically significant throughput difference between stock and RT Linux.

**Branch-miss count reduction is not branch-miss rate.** These four reports do not contain a total branch count. The separate [earlier stock report](../lab/lab4_files/perf_unsorted_stock.txt) explicitly reports `branches:u` as `<not supported>`. Therefore, the fraction `branch-misses / branches` cannot be calculated from the available records. The 99.89% figure above compares miss counts between two runs, not misses as a percentage of all branches. The earlier report also records a different unsorted elapsed time, 9.055432323 s; it is a separate run and is not mixed into the four-column comparison.

### Timing scope and the actual source

In the updated [sort_v1.c](../lab/lab4_files/lab4_files_f26/c_tests/sort_v1.c), the active optional sort is:

```c
clock_t start = clock();
#ifdef SORTED
    qsort(data, arraySize, sizeof(data[0]), cmp);
#endif
```

Consequently, defining `SORTED` makes the program's internal `clock()` interval include **both the sort and the repeated scans**. The old commented-out `qsort` above the timer is not the active implementation. `perf` elapsed time covers the entire program, including data generation, sorting, scanning and other overhead. The table uses `perf` wall-clock elapsed time; the saved reports do not include the program's own printed CPU-time value.

The current source supports building the two variants as follows; this is a reproduction procedure, not a recovered record of the original build commands:

```bash
gcc -std=c99 -O0 -o sort_v1 sort_v1.c
gcc -std=c99 -O0 -DSORTED -o sort_v1_sorted sort_v1.c
perf stat -e cycles:u,instructions:u,branch-misses:u ./sort_v1
perf stat -e cycles:u,instructions:u,branch-misses:u ./sort_v1_sorted
```

The explicit `-O0` preserves the intended teaching example. The provided program never prints `sum`, so an optimizing compiler could remove the unused computation or replace the conditional branch. The original compiler flags are not saved in these reports; any optimized follow-up should make the result observable and inspect the generated code before comparing it with these measurements.

## 8. Timing diagram and tools for execution time and latency

For one job of a process, define:

- \(t_a\): arrival/release time, when the job becomes eligible to run.
- \(t_s\): time it first starts executing.
- \(t_f\): time it finishes.
- \(t_d\): absolute deadline.

```text
Time ---------------------------------------------------------------->
           t_a                 t_s                    t_f       t_d
            |                   |                      |         |
            | Waiting / ready   |  Process executes     |  Slack  |
            +-------------------+======================+---------+
            <-------------------><--------------------->
             Startup latency L    Execution interval E
                 t_s - t_a             t_f - t_s

            <------------------------------------------>
                      Response time R = t_f - t_a
            <---------------------------------------------------->
                      Relative deadline D = t_d - t_a
```

For this simple uninterrupted execution, \(L=t_s-t_a\), \(E=t_f-t_s\), and \(R=L+E\). Meeting the deadline requires \(t_f\leq t_d\). If the job blocks or is preempted after starting, \(t_f-t_s\) is an **elapsed execution interval**, including those gaps; actual CPU execution time is the sum of intervals during which it runs on a CPU.

| Quantity | Suitable tool and measurement |
|---|---|
| Elapsed interval \(t_f-t_s\) | Read `clock_gettime(CLOCK_MONOTONIC, ...)` at the start/end of the chosen code region; Python can use `time.perf_counter()` |
| CPU time spent executing | Use C `clock()`, `CLOCK_PROCESS_CPUTIME_ID`, or `CLOCK_THREAD_CPUTIME_ID`; process CPU time may sum across multiple threads |
| Whole-program timing and performance | Shell `time` reports real/user/system time; `perf stat` reports elapsed time, task-clock and selected performance counters |
| Timer-release/wakeup latency | Use `cyclictest` to compare scheduled wakeup times with actual thread execution times and collect min/average/max or a histogram |
| A particular runnable task's scheduling delay | Trace `sched_wakeup` and its subsequent switch onto a CPU with ftrace/trace-cmd or `perf sched`; distinguish runnable time from any earlier external event |
| Physical event-to-response delay | Use an oscilloscope/logic analyzer: trigger on an external arrival signal and observe a GPIO asserted at handler start |
| Instrumented execution interval | Set a GPIO high at entry and low at completion; its high pulse width approximates the elapsed interval, including preemption |

The Linux [clock documentation](https://man7.org/linux/man-pages/man3/clock_gettime.3.html) distinguishes monotonic elapsed time from process/thread CPU clocks. The [cyclictest documentation](https://wiki.linuxfoundation.org/realtime/documentation/howto/tools/cyclictest/faq) describes its scheduled-versus-actual wakeup measurement.

**Lab connection:** Lab 4 uses `perf` for the sort program, `cyclictest` for unloaded/loaded scheduling latency, and an oscilloscope for GPIO square-wave timing and jitter before/after PREEMPT_RT. A square-wave period alone does not separately reveal arrival-to-start latency; that requires a known release/event reference. GPIO instrumentation introduces overhead, which should be considered when interpreting short intervals. Observed maximum latency is evidence from that test, not proof of an absolute worst-case bound.

### Actual latency measurements from our files

The final histogram summaries provide the following wakeup latencies. Values are in microseconds, with four thread values listed in thread order 0–3.

| Saved test | Minimum (µs) | Average (µs) | Maximum (µs) | Histogram overflows |
|---|---|---|---|---|
| Stock, idle | 4 / 4 / 4 / 4 | 9 / 10 / 10 / 9 | 2605 / 1880 / 2119 / 2697 | 7 / 8 / 1 / 2 |
| RT, unloaded | 4 / 4 / 4 / 4 | 13 / 12 / 12 / 11 | 54 / 110 / 98 / 72 | 0 / 0 / 0 / 0 |
| RT, loaded | 5 / 6 / 6 / 5 | 11 / 13 / 12 / 11 | 68 / 80 / 72 / 68 | 0 / 0 / 0 / 0 |

Sources: [stock idle](../lab/lab4_files/hist_stock_idle.txt), [RT unloaded](../lab/lab4_files/lab4_files_f26/c_tests/cyclic_rt_unloaded.txt), and [RT loaded](../lab/lab4_files/lab4_files_f26/c_tests/cyclic_rt_loaded.txt). Use the final summaries rather than intermediate screen-refresh output in the RT files.

Each test contains 300,000 samples per thread, including any histogram overflows. The histogram has bins 0–499 µs, so overflow samples must not be discarded: the stock file's worst recorded delay is **2697 µs**, even though its displayed bins stop at 499 µs. The largest recorded RT delays are **110 µs unloaded** and **80 µs loaded**.

These records illustrate why average latency alone is insufficient: stock idle averages are small, yet rare millisecond-scale delays occur. The loaded RT maximum being lower than the unloaded maximum does not prove that load improves latency; these are finite samples under different conditions. A stock-loaded result is not present in this folder, so a complete stock/RT-by-idle/load comparison cannot be claimed.

## 9. Two Linux kernel functions

### A. Process management and scheduling

The kernel creates and terminates processes/threads, maintains their execution state, and schedules runnable threads on CPUs. It saves and restores CPU context when switching tasks, and supports priorities, scheduling policies, signals, and synchronization.

```text
                       scheduler dispatch
      READY ----------------------------------> RUNNING
        ^                                         |  |
        | resource/event available                |  | completion
        |                                         |  v
      BLOCKED <-----------------------------------+ EXIT
                    sleep / I/O / wait

      RUNNING -- preemption or time-slice expiry --> READY
```

In Lab 3, the control program must share CPU resources with the display and other services. In Lab 4, multiple `sort_v1` instances create CPU contention, while `cyclictest` measures the resulting wakeup delay. `sched_setscheduler(..., SCHED_FIFO, ...)` requests a real-time scheduling policy for the calling thread. Such a thread can run until it blocks, yields, or is preempted by higher-priority runnable real-time work, subject to system controls such as RT throttling. PREEMPT_RT reduces important sources of non-preemptible kernel latency; it does not remove the need to analyze application timing.

Our saved `chrt` outputs directly confirm this distinction:

| Program | Scheduling policy | Priority | Recorded conditions |
|---|---|---:|---|
| `test_rt_v16` | `SCHED_FIFO` | 49 | Unloaded and with 20 looping sort workloads |
| `blink_v7` | `SCHED_OTHER` | 0 | Unloaded and with 20 looping sort workloads |
| Sampled `sort_v1` load process | `SCHED_OTHER` | 0 | Loaded snapshots |

Sources: [test2_chrt.txt](../lab/lab4_files/lab4_files_f26/c_tests/test2_chrt.txt), [test4_chrt.txt](../lab/lab4_files/lab4_files_f26/c_tests/test4_chrt.txt), and [capture.sh](../lab/lab4_files/lab4_files_f26/c_tests/capture.sh). Both logs identify the running kernel as `6.18.57-rt7-v8+` with `PREEMPT_RT`. Booting an RT kernel does not automatically turn every application into a `SCHED_FIFO` task: the application must request that policy. No oscilloscope captures are included here, so these policy records alone do not establish a numerical square-wave jitter improvement.

### B. Memory management

The kernel manages physical RAM and each process's virtual address space. It establishes page mappings and protection, allocates memory, handles page faults, and supports demand paging and swapping. Hardware MMUs enforce the mappings and access permissions configured by the kernel.

```text
 Process A virtual pages ----+
                             +--> page tables + MMU --> physical RAM
 Process B virtual pages ----+
                                  |
                                  +--> page fault --> kernel handling
```

Separate virtual address spaces prevent ordinary processes from freely reading or corrupting each other's memory. A page fault may require allocating a page or retrieving data, producing unpredictable delay.

In Lab 4, the implemented `test_rt_v16.c` uses `mlockall(MCL_CURRENT | MCL_FUTURE)` and stack prefaulting to reduce memory-related timing uncertainty. Locking memory prevents selected pages from being swapped out; touching the anticipated stack pages in advance prepares them before the time-critical section. Applications must check that these operations succeed and prepare their working memory. Memory locking does not remove all possible allocation, mapping, or cache delays.

## 10. Raspberry Pi boot sequence and ELF

### A. Traditional boot sequence associated with `start.elf`

The question's `start.elf` refers to the traditional VideoCore-led boot chain used by older Raspberry Pi models. The early stages are firmware running before Linux, **not Linux processes**.

```text
Power/reset
    |
    v
VideoCore boot ROM in the SoC
    |
    v
bootcode.bin from the FAT boot partition
    |
    v
start.elf GPU firmware + matching fixup.dat
    |
    +--> boot configuration, device tree, kernel image
    v
ARM CPU executes Linux kernel
    |
    v
Root filesystem --> PID 1 / systemd --> services --> applications
```

| Step | Hardware activated or initialized | Software and execution location |
|---|---|---|
| 1. Power/reset | Power rails and reset logic; VideoCore processor starts while ARM execution is initially held back | Immutable boot ROM executes on VideoCore inside the SoC |
| 2. Load early boot code | SD interface accesses the FAT boot filesystem; early on-chip memory/cache is used before external RAM is ready | ROM loads `bootcode.bin`; it runs on VideoCore and initializes SDRAM |
| 3. Start main firmware | External RAM becomes usable; firmware configures clocks, memory allocation and relevant display/hardware settings | `start.elf` runs on VideoCore from RAM, with matching `fixup.dat` |
| 4. Prepare ARM boot | Kernel and device-tree data are placed in RAM; ARM is released to the kernel entry point | Firmware reads boot configuration and kernel command-line information and loads the selected kernel, device tree/overlays, and optional initramfs |
| 5. Linux initialization | ARM initializes its kernel execution environment, memory management, interrupts, timers and configured device drivers | Linux executes on ARM; it discovers/configures devices and mounts the root filesystem, optionally using initramfs first |
| 6. User space | Remaining services and configured peripherals become available as drivers/services initialize | ARM runs PID 1, normally `systemd`, followed by services, login/desktop and applications |

Hardware initialization is staged: a device described by the device tree is not necessarily fully operational until its Linux driver probes it. `config.txt`, `cmdline.txt`, and device-tree files are input data, not executable processes.

### B. The Pi 4 used in our labs

**Pi 4 replaces the SD-card `bootcode.bin` stage with a bootloader in on-board SPI EEPROM.** Its normal chain is:

```text
BCM2711 boot ROM
    --> SPI EEPROM bootloader
    --> selected boot device / FAT boot partition
    --> start4.elf + fixup4.dat
    --> selected ARM kernel + device tree
    --> Linux root filesystem
    --> systemd and user applications
```

The early Pi 4 firmware/bootloader stages run on the VideoCore side. The EEPROM bootloader initializes the memory and boot-device access needed to load the next stage and follows its configured boot order. Linux then runs on the ARM Cortex-A72 cores. `bootcode.bin` is not part of the Pi 4 normal boot path, and Pi 4 uses `start4.elf` rather than the older `start.elf` name. See the official [boot documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#boot-sequence) and [boot-file documentation](https://www.raspberrypi.com/documentation/computers/configuration.html#boot-folder-contents).

### C. Boot file names and locations

The FAT boot partition is mounted at **`/boot/firmware`** in the Lab 4 instructions. Older Raspberry Pi OS installations commonly mount it at **`/boot`** instead. Before Linux starts, firmware accesses files in that partition directly; it does not use Linux mount paths.

| File/location | Purpose |
|---|---|
| SoC boot ROM | Immutable first-stage code; not an SD-card file |
| On-board SPI EEPROM, Pi 4 | Bootloader and its configuration, including boot order; not an ordinary file in `/boot/firmware` |
| Boot-partition `bootcode.bin`, older Pi | Early VideoCore loader; omitted from the normal Pi 4 chain |
| Boot-partition `start.elf` / `fixup.dat`, older Pi | Main VideoCore firmware and matching memory-fixup data |
| `/boot/firmware/start4.elf` / `fixup4.dat`, Pi 4 | Pi 4 main VideoCore firmware and matching fixup data; variants can be selected by configuration |
| `/boot/firmware/config.txt` | Firmware settings, kernel selection, device-tree parameters and overlays |
| `/boot/firmware/cmdline.txt` | Linux kernel command line, including root-device and console options |
| `/boot/firmware/kernel8.img` | Typical 64-bit ARM kernel image for Pi 4 |
| `/boot/firmware/kernel8-rt.img` | Custom real-time kernel filename specified by the Lab 4 handout |
| `/boot/firmware/bcm2711-rpi-4-b.dtb` | Base hardware description for Pi 4 Model B |
| `/boot/firmware/overlays/*.dtbo` | Additional hardware configuration, such as enabled interfaces or display hardware |
| Optional initramfs image in the boot partition | Early user-space filesystem, when configured; name depends on the installation |
| Root filesystem `/sbin/init`, normally resolving to systemd | PID 1 entry point for user-space initialization |
| `/lib/modules/<kernel-release>/` on root filesystem | Loadable modules matching the running kernel |

**Lab 4 connection:** the current v5 handout, page 24, instructs copying `arch/arm64/boot/Image` to `/boot/firmware/kernel8-rt.img`, installing the DTB/overlay files, and selecting the image with `kernel=kernel8-rt.img` in `config.txt`. Its kernel-build section specifies source version 6.18.57 and patch 6.18.56-rt7. More importantly, our October 26 `test2_chrt.txt` and `test4_chrt.txt` contain actual `uname -a` output reporting **`6.18.57-rt7-v8+` and `PREEMPT_RT`**, confirming that an RT kernel was running during those tests. This supersedes the older review notes' 6.1.93 version. The logs do not contain the installed `config.txt`, so `kernel8-rt.img` is the handout's prescribed image name rather than a directly verified filename on the running Pi.

**Lab 3 connection:** the robot application starts at the user-space stage. The handout's preferred method is an `@reboot` cron entry invoking an absolute-path shell script for `run_test.py`. This happens after Linux starts the relevant service, not in boot ROM or GPU firmware. Starting the application at boot is also distinct from immediately moving the motors: our current `run_test.py` waits for its START button.

### D. What is ELF?

**ELF means Executable and Linkable Format.** It is a structured binary format used for executables, relocatable object files, shared libraries, and core dumps.

An ELF file contains an ELF header identifying properties such as its target architecture, word size, byte order, and entry point. Program headers describe segments to load into memory; section headers describe material such as code, data, symbols, and relocation information used by linkers and other tools. Not every ELF file needs every kind of table or section. See the [Linux ELF reference](https://man7.org/linux/man-pages/man5/elf.5.html).

`start.elf` is VideoCore firmware packaged in ELF format. **ELF is a file format, not a CPU architecture**: this file is not an ordinary ARM Linux application simply because Linux programs also commonly use ELF. Its firmware code executes on VideoCore, while the Linux kernel and our Python/C applications execute on ARM. The bootable kernel `.img` is also distinct from the build's ELF `vmlinux` file.

## Local sources used

- [Lab 3 handout](../lab/lab3_files/Lab%203_Fall2026_v4.pdf): pages 7–10 for 6 V motor power, VCC/STBY, control signals and 1 kΩ resistors; pages 23–24 for startup methods.
- [motor_control.py](../lab/lab3_files/motor_control.py) and [two_wheel.py](../lab/lab3_files/two_wheel.py): actual GPIO assignments, PWM, stop behavior and direction changes.
- [rolling_control.py](../lab/lab3_files/week2/rolling_control.py): per-wheel deque history and screen positions.
- [run_test.py](../lab/lab3_files/week2/run_test.py): wheel orientation, timed maneuvers, START/STOP controls and timeout.
- [Lab 4 v5 handout](../lab/lab4_files/Lab%204_Fall2026_v5.pdf): performance-measurement instructions, kernel versions, and page 24 boot-image installation.
- [sort_v1.c](../lab/lab4_files/lab4_files_f26/c_tests/sort_v1.c): actual array size, number of scans, condition, optional sort and timer placement.
- [test_rt_v16.c](../lab/lab4_files/lab4_files_f26/c_tests/test_rt_v16.c): real-time scheduling and memory preparation.

> 提交前核对：第 9 题课堂“四项内核功能”的准确命名。第 7 题已使用新文件夹中的真实实验数据，无需再补空表；总分支数不受支持，因此没有虚构 branch-miss rate。
