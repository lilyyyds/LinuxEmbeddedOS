# ECE 5725 Lab 4 — Stock Linux vs PREEMPT_RT: Results and Analysis

**Board:** Raspberry Pi 4B (`cl2939-bmr98`), 4 cores, BCM GPIO 13 for square waves
**Data collected:** 30 Nov 2026, with `week1_noscope.sh` (stock kernel) and `week2_noscope.sh` (RT kernel)
**Raw data:** `../lab4_week1_stock/results/stock_20261130_161827/` and `results/rt_20261130_163716/` in this folder
**Status:** perf and cyclictest are done on both kernels ✅ · oscilloscope tests are not done yet ⏳ (Section 7)

> 中文导读：这份报告分三块。①这个实验在干什么、为什么做；②已经做完的两项测试（perf 和 cyclictest），原系统和 RT 内核的对比分析；③最后是还没做的示波器部分：要做什么、有什么意义、该记录什么。

---

## 0. Summary at a glance

| Test | Stock kernel (6.18.50, `PREEMPT`) | RT kernel (6.18.57-rt7, `PREEMPT_RT`) | What it means |
|---|---|---|---|
| perf, unsorted `sort_v1` | 9.368 s, IPC 0.73, 327.7 M branch-misses | 9.413 s, IPC 0.73, 327.6 M branch-misses | Same work, same speed (RT is +0.5%) |
| perf, sorted `sort_v1` | 4.056 s, IPC 1.68, 0.37 M branch-misses | 4.058 s, IPC 1.69, 0.37 M branch-misses | Sorting makes the loop **2.3× faster** on both |
| cyclictest idle, worst case | 115 µs | 86 µs | Both are low; neither has samples > 500 µs |
| cyclictest loaded, worst case | 72 µs | 89 µs | One outlier each; look at the tail instead |
| cyclictest loaded, wake-ups > 30 µs | 1,719 of 1.2 M | **380** of 1.2 M | **RT has ~4.5× fewer late wake-ups under load** |
| cyclictest loaded, 99.9th percentile | 33 µs | **24 µs** | RT's latency distribution is tighter under load |
| Oscilloscope: Python, C, RT square waves | not measured yet | not measured yet | Section 7 |

**One-sentence conclusion:** the RT kernel does **not** make ordinary computation faster, but under full CPU load it wakes high-priority threads late much less often. On this Raspberry Pi OS release, though, the gap is much smaller than the handout suggests, because the stock kernel is already fully preemptible (`PREEMPT`).

> 中文：RT 内核不会让计算变快（perf 几乎一样），它的价值在"满载时更准时"：迟到的唤醒次数少了约 4.5 倍。但现在的原系统内核本身已经是 `PREEMPT`（完全可抢占），所以差距没有讲义描述的那么夸张。

---

## 1. What Lab 4 is about, and why it matters

Lab 4 asks one big question: **how predictable is Linux timing, and what does a real-time kernel change?** It attacks the question from three angles:

| Experiment | Question | Tool | Real-world relevance |
|---|---|---|---|
| A. Sorted vs unsorted loop | How efficiently does the CPU run a program? | `perf stat` | Performance tuning, understanding CPU pipelines |
| B. Wake-up latency | How late can a high-priority task start? | `cyclictest` | Robots, motor control, audio, anything with deadlines |
| C. Square waves on GPIO | How precisely can software drive real hardware? | Oscilloscope | Bit-banging protocols, PWM, sensors, actuators |

Everything is measured twice: on the **stock Raspberry Pi OS kernel** (Week 1) and on a **PREEMPT_RT kernel you built yourself** (Week 2). Then the two are compared.

Key terms:

- **Latency (延迟):** time from "this task should run now" to "this task actually runs."
- **Jitter (抖动):** how much that latency varies from one time to the next.
- **Real-time ≠ fast.** Real-time means *bounded and predictable* timing. A system can be fast on average and still occasionally very late. For a motor controller, one late deadline can matter more than a good average.
- **PREEMPT_RT** turns most kernel spinlocks into sleeping, priority-inheriting locks and moves interrupt handlers into schedulable threads. A high-priority task can then interrupt (preempt) almost any kernel code instead of waiting for it to finish.

> 中文：这个实验不是"编译个内核"那么简单。它把三件事连起来：CPU 执行效率（perf）、操作系统调度延迟（cyclictest）、真实 GPIO 输出的精度（示波器），再看实时内核到底改变了什么。实时的意思是"最坏情况有上限、可预测"，不是"平均更快"。

---

## 2. Test setup — what was actually running

### 2.1 The two kernels

| | Stock | RT |
|---|---|---|
| `uname -a` | `6.18.50+rpt-rpi-v8 #1 SMP PREEMPT Debian 1:6.18.50-1+rpt1 (2026-09-11)` | `6.18.57-rt7-v8+ #1 SMP PREEMPT_RT Mon Oct 19 19:15:53 EDT 2026` |
| Source | Raspberry Pi OS package | Built by us: 6.18.57 source + `patch-…-rt7` (`../lab4_files/patch.log`, `make.log`, `modules_install.log`) |
| Boot selection | default `kernel8.img` | `kernel=kernel8-rt.img` in `/boot/firmware/config.txt` |
| `/sys/kernel/realtime` | absent | `1` (RT kernel confirmed) |
| Extra boot args | — | `dwc_otg.fiq_enable=0 dwc_otg.fiq_fsm_enable=0 dwc_otg.nak_holdoff=0` (handout USB/FIQ settings for RT) |
| `CONFIG_HZ` | 250 | not exposed (`/proc/config.gz` absent) |
| CPU governor | `ondemand` | `ondemand` |
| `sched_rt_runtime_us` | 950000 | 950000 |

> 中文：两个内核用的是同一块板子、同样的调频策略（ondemand）、同样的测试脚本。注意原系统是 `PREEMPT`（完全可抢占，桌面用的低延迟配置），不是老版本那种 `PREEMPT_VOLUNTARY`，所以它本身延迟已经不错了。

### 2.2 How the tests were run

Both kernels ran the identical script (`lab4_auto.sh`, called by `week1_noscope.sh` / `week2_noscope.sh`):

1. Compile `sort_v1.c` twice: `gcc -std=c99 -o sort_v1` and `gcc -std=c99 -DSORTED -o sort_v1_sorted`.
2. `perf stat -r 3` on each binary (3 repeats, mean ± spread), plus one plain `perf stat` run like the handout's.
3. `cyclictest -p 90 -m -t4 -l 10000` (quick check).
4. `cyclictest -p 90 -m -h 500 -t4 -l 300000`, **unloaded**.
5. Start **20 copies of `sort_v1`** in endless loops, wait 10 s, then repeat step 4 **loaded**.
6. Throughout, log per-core CPU %, temperature and throttle flags every 2 s, and save `ps`/`chrt` snapshots.

Load verification (handout: "use htop to make sure the cores remain busy"): the CPU log shows **all four cores at 100% for the entire loaded run** on both kernels, and the snapshot shows `total sort_v1 running: 20`.

**Background check:** during the unloaded runs CPU use was 0% (stock) and 1% (RT), so nothing else was competing.

> 中文：两边用的是同一个脚本、同样的参数，负载期间 4 个核一直 100%，空载时后台几乎为 0。这保证了对比是公平的。

### 2.3 A discarded run (worth mentioning)

The first full RT run (`results/rt_20261130_152724/`) gave worst cases of **210–288 µs**. Its environment snapshot showed a **`python` process at 17% CPU plus several `v3d_render` GPU workers**, probably the final-project GUI still running. After stopping it, the rerun (`rt_20261130_163716`) gave **42–89 µs**. The first run is excluded from the comparison, but it shows that **latency measurements are very sensitive to background activity, especially graphics/GPU work.**

> 中文：第一次 RT 测试时后台开着一个 python 图形程序，最坏延迟到了 288 µs；关掉后重跑只有 89 µs。这说明延迟测试对后台活动非常敏感。报告里可以作为一个"实验教训"写进去。

---

## 3. Experiment A — perf: sorted vs unsorted data

### 3.1 What the program does

`sort_v1.c` creates 32,768 random integers in 0–255, then 20,000 times walks through the array and adds every element that is `>= 128`. The `-DSORTED` version sorts the array **once** before the loop. The work (number of additions and comparisons) is the same, and only the **order of the data** changes.

> 中文：这不是比较两种排序算法。两个版本做的计算量几乎一样，唯一的区别是数据的顺序。

### 3.2 Results (mean of 3 runs)

| Kernel | Version | Time (s) | Instructions | Cycles | IPC | Branch-misses | Clock |
|---|---|---|---|---|---|---|---|
| Stock | unsorted | 9.368 ± 0.000 | 10.173 G | 14.020 G | 0.73 | 327,721,699 | 1.498 GHz |
| Stock | sorted | 4.056 ± 0.020 | 10.191 G | 6.067 G | 1.68 | 372,111 | 1.497 GHz |
| RT | unsorted | 9.413 ± 0.002 | 10.173 G | 14.026 G | 0.73 | 327,623,528 | 1.492 GHz |
| RT | sorted | 4.058 ± 0.009 | 10.191 G | 6.045 G | 1.69 | 373,543 | 1.492 GHz |

(`branches` shows `<not supported>` on this Pi's perf build, so a branch-miss *rate* can't be computed. Compare the absolute miss counts instead.)

### 3.3 Analysis

**Why sorted is 2.3× faster.** The `if (data[c] >= 128)` branch is the key.

- **Random data:** the branch is taken or not taken unpredictably (about 50/50). The CPU's **branch predictor** guesses wrong about half the time. Each wrong guess flushes the pipeline and throws away speculative work. Result: **327 million mispredictions**.
- **Sorted data:** the branch is "not taken" for the first half of the array, then "taken" for the second half. The predictor learns this almost immediately. Mispredictions drop to **0.37 million (about 880× fewer)**.
- The instruction count is essentially unchanged (10.17 G vs 10.19 G; the extra 0.18% is the one-time sort). What changes is **cycles**: 14.0 G → 6.1 G. **IPC (instructions per cycle) jumps from 0.73 to 1.68**: the pipeline stops stalling.
- Rough cost of one misprediction: (14.02 G − 6.07 G cycles) / (327.7 M − 0.37 M misses) ≈ **24 cycles per mispredicted branch**. That is an upper estimate, since it also includes small cache effects, but it is the right order of magnitude for the Cortex-A72's deep out-of-order pipeline.

**Stock vs RT:** practically identical. Unsorted is 0.5% slower on RT, and sorted is the same within noise. This is expected: `sort_v1` is pure user-space computation that never calls the kernel. PREEMPT_RT changes how the **kernel** schedules and locks; it does not make the CPU execute user code faster. In heavier, syscall- or interrupt-intensive workloads, RT usually costs some **throughput** in exchange for **latency**.

Side notes: `context-switches: 0` is a perf artifact of counting user mode only (`:u`), not proof that the process was never preempted. The clock was 1.49–1.50 GHz (the Pi 4 maximum) in all perf runs, so no thermal throttling affected them.

> 中文：排序后快 2.3 倍，是因为 CPU 的分支预测。随机数据时 `if (>=128)` 猜不准，每猜错一次就要清空流水线，代价约 24 个周期；排好序后规律很简单，猜错次数少了约 880 倍，IPC 从 0.73 升到 1.68。RT 内核对这种纯计算程序没有影响（只差 0.5%），因为 RT 改的是内核调度，不是 CPU 执行用户代码的速度。

---

## 4. Experiment B — cyclictest: wake-up latency

### 4.1 What cyclictest measures

`cyclictest -p 90 -m -h 500 -t4 -l 300000` creates **4 threads** (`-t4`), each at real-time priority **SCHED_FIFO 90** (`-p 90`), with memory **locked** (`-m`). Each thread repeatedly asks to be woken at an exact future time and measures **how late it actually woke up**. It does this **300,000 times** (`-l`) and builds a **histogram up to 500 µs** (`-h 500`). Anything later than 499 µs counts as an "overflow."

This is exactly the situation of a real-time control loop: "wake me every 1 ms so I can read a sensor and update a motor." Latency here is the delay the OS adds before your code can react.

The run took 300 s per histogram (300,000 wake-ups at a 1 ms interval), matching the handout's "about 5 minutes."

> 中文：cyclictest 模拟一个"每 1 ms 醒一次"的实时控制循环，测量每次实际醒来比预定时间晚了多少。4 个线程、优先级 90、锁定内存，每个线程测 30 万次，超过 499 µs 的算溢出。

### 4.2 Raw summary (µs)

| Kernel | Condition | Min | Avg (per thread) | Max (per thread) | Overflows |
|---|---|---|---|---|---|
| Stock | 10k check | 4 | — | 52 / 92 / 31 / 58 | 0 |
| Stock | 300k unloaded | 4 | 11 / 10 / 10 / 11 | 115 / 60 / 61 / 65 | 0 |
| Stock | 300k loaded | 5 | 12 / 14 / 14 / 11 | 54 / 72 / 56 / 70 | 0 |
| RT | 10k check | 4 | — | 66 / 58 / 37 / 47 | 0 |
| RT | 300k unloaded | 4 | 12 / 10 / 11 / 12 | 63 / 86 / 57 / 65 | 0 |
| RT | 300k loaded | 6 | 11 / 11 / 9 / 11 | 45 / 48 / 42 / 89 | 0 |

### 4.3 The tail of the distribution

The **max** is a single sample out of 1.2 million (4 threads × 300k). One unlucky interrupt decides it, so it is a noisy statistic. A better way to compare is to look at the **tail**: how often latency exceeds a threshold, and the high percentiles. All numbers below combine all 4 threads (1.2 M samples):

| Kernel / condition | Median | 99th pct | 99.9th pct | 99.99th pct | > 20 µs | > 30 µs | > 50 µs |
|---|---|---|---|---|---|---|---|
| Stock, unloaded | 11 | 17 | 34 | 47 | 7,438 | 1,975 | 50 |
| RT, unloaded | 12 | 18 | 47 | 65 | 9,236 | 3,895 | 843 |
| Stock, loaded | 13 | 20 | 33 | 43 | 9,147 | 1,719 | 20 |
| **RT, loaded** | **11** | **17** | **24** | **37** | **2,156** | **380** | **2** |

![cyclictest histograms](report_figures/cyclictest_hist_stock_vs_rt.png)

*Figure 1 — Latency histograms, log scale. Left: idle. Right: 20× sort_v1 load. Under load the RT curve (blue) drops off much faster than stock (red).*

![latency tail](report_figures/cyclictest_tail_stock_vs_rt.png)

*Figure 2 — Number of wake-ups later than X µs. Lower is better. Solid lines are loaded. RT loaded (solid blue) is the lowest curve beyond about 15 µs.*

For an Excel version of the histogram, `results/hist_compare.csv` has the columns `latency_us, stock_unloaded, stock_loaded, rt_unloaded, rt_loaded`.

### 4.4 Analysis

1. **Averages are about the same (9–14 µs per thread on both kernels).** Both kernels handle the *typical* wake-up equally well. Average latency is not where real-time kernels differ.

2. **Under load, RT is clearly better in the tail.** With all 4 cores at 100%:
   - wake-ups later than 30 µs: **1,719 (stock) vs 380 (RT)**, 4.5× fewer;
   - later than 50 µs: **20 vs 2**;
   - 99.9th percentile: **33 µs vs 24 µs**.

   This is the PREEMPT_RT design goal. When the CPU is busy, a stock kernel sometimes has to finish a non-preemptible kernel section (a spinlock-held region, a softirq, an interrupt handler) before the priority-90 thread can run. On RT those sections are preemptible or run as threads, so the high-priority thread gets the CPU sooner and more consistently. Load *improved* RT's tail compared with RT idle, while it barely changed stock's.

3. **The single worst sample (89 µs RT loaded vs 72 µs stock loaded) does not contradict this.** It is one sample out of 1.2 M (only one RT thread had it; the other three stayed ≤ 48 µs). A single max needs many repeated runs to compare reliably; the tail counts above are far more robust.

4. **RT idle has a longer tail than stock idle** (843 vs 50 samples above 50 µs). A likely explanation is the `ondemand` CPU governor. When idle, the cores drop to a low clock and go into deep idle states, and waking from them and ramping the frequency adds delay. Under load, the cores stay at full speed, so that cost disappears. The RT kernel may also handle idle-state exit differently. This was **not separately verified**. Rerunning with `performance` governor (`echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor`) would test it. Treat this point as a hypothesis in the report.

5. **The gap is much smaller than the handout implies.** The handout expects the stock kernel to show large outliers. Today's stock kernel (`PREEMPT`, full preemption) already keeps every wake-up under 115 µs here. In October, our archived stock idle run (`../lab4_files/hist_stock_idle.txt`) showed **1,880–2,697 µs** worst cases with 18 overflows. The conditions of that run (background programs, display activity) were not recorded, so it can't be compared directly. Section 2.3 shows background activity alone can raise latency several times.

6. **Neither kernel had any overflow (> 499 µs)** in the clean runs, so the histograms capture the true maximum.

> 中文要点：
> - 平均延迟两边一样（约 11 µs），差别在"尾巴"。
> - **满载时 RT 明显更稳**：超过 30 µs 的次数少了 4.5 倍，超过 50 µs 的只有 2 次（原系统 20 次），99.9% 分位从 33 µs 降到 24 µs。原因是 RT 把内核里不可抢占的部分（自旋锁、软中断、中断处理）变成可抢占的线程，高优先级任务不用排队等。
> - 单个最大值（RT 89 vs 原系统 72）只是 120 万次里的一次，偶然性很大，不能单独作为结论。
> - RT 空载的尾巴反而比原系统长，可能是 ondemand 调频（空载降频，唤醒时要先升频），这一点没有单独验证，写成推测。
> - 现在的原系统内核已经是完全可抢占的，所以差距没有讲义说的大。10 月存档的 1880–2697 µs 那次测试条件不明，不要直接拿来比。

### 4.5 Scheduling evidence (`chrt`)

| Process | Kernel | Policy | Priority |
|---|---|---|---|
| cyclictest worker threads | stock and RT | `SCHED_FIFO` | 90 |
| `sort_v1` (load) | stock and RT | `SCHED_OTHER` | 0 |

`sort_v1` runs in the normal time-sharing class. Any `SCHED_FIFO` thread preempts it immediately on both kernels. The difference between kernels is how long the *kernel itself* can block that preemption. Full output: `results/rt_20261130_163716/sched_snapshots.txt` and `../lab4_week1_stock/results/stock_20261130_161827/sched_snapshots.txt`.

---

## 5. Caveats (things to state honestly in the report)

| Issue | Effect | Mitigation |
|---|---|---|
| **Thermal throttling under load.** Both kernels reached 83–84 °C, and `vcgencmd get_throttled` = `0x80008` (soft temperature limit active) | CPU clock reduced during the loaded runs | Same on both kernels, so the comparison is fair. Add a heatsink/fan for future runs |
| `ondemand` governor | Idle latency includes frequency-ramp/idle-exit costs | Optional rerun with `performance` governor |
| One run per condition | Max values are noisy | Use tail counts/percentiles (done above). Repeat runs would strengthen this |
| perf can't count `branches` on this build | No branch-miss *rate* | Absolute misses still tell the story |
| One thread lost 5 samples (stock loaded: 299,995) | Negligible | cyclictest stops all threads when the first finishes |
| First RT run had background GUI load | Invalid (210–288 µs) | Excluded and rerun; kept as a lesson |

---

## 6. Week 1 / Week 2 checklist status

| Handout item | Status | Evidence |
|---|---|---|
| `uname -a` for both kernels | ✅ | `results/uname_week2_rt.txt`, `../lab4_week1_stock/results/uname_week1_stock.txt` |
| cyclictest 10k + 300k histograms, stock unloaded/loaded | ✅ | `stock_20261130_161827/` |
| cyclictest 10k + 300k histograms, RT unloaded/loaded | ✅ | `rt_20261130_163716/` |
| Histograms charted | ✅ | Figures 1–2, `hist_compare.csv` for Excel |
| perf sort_v1 unsorted/sorted, both kernels | ✅ | `perf_*.txt` in both run folders |
| Kernel patched, built, installed, booted | ✅ | `../lab4_files/patch.log`, `make.log`, `modules_install.log`, `/sys/kernel/realtime = 1` |
| SD card backups (compiled + installed) | ❓ | Not stored in these folders, so confirm you have them |
| blink_v3.py / blink_v7 sweeps, unloaded/loaded (stock) | ⏳ | Needs oscilloscope |
| test_rt_v16 sweep and final tests (RT) | ⏳ | Needs oscilloscope |
| Final chrt table for square-wave programs | ⏳ | Recorded automatically during the scope runs |

---

## 7. Not done yet — the oscilloscope tests

> 中文：这一部分还没做，因为需要示波器。下面解释每个测试要干什么、为什么要做、需要记录什么。有示波器以后，在对应的 SD 卡上跑 `sudo bash week1.sh` 或 `sudo bash week2.sh`，脚本会自动跳过已完成的步骤，只做示波器部分。

### 7.1 Why the oscilloscope matters

cyclictest measures latency **inside the OS** (software timestamps). The oscilloscope measures what actually comes out of the **GPIO pin**: the real electrical signal, including program overhead, scheduling delays, library overhead and GPIO access time. It is the end-to-end proof of timing quality. If the scope's measured frequency is within **10%** of the requested one, the handout counts the wave as "stable." The highest stable frequency marks the **"knee"** where software timing breaks down.

How it works: the script starts each program at each setting and records `chrt` (policy/priority). You read the frequency on the scope and type it in (e.g. `12.3k`). Expected-vs-measured tables and error % are written to `results/ALL_WAVES.csv` and the report.

Wiring: probe on **GPIO 13 (physical pin 33)**, ground clip on any GND pin.

### 7.2 Test C1 — Python `blink_v3.py` (stock kernel, Week 1, step 3)

- **What:** Python toggles GPIO 13 with `GPIO.output()` and waits with `time.sleep(1/(2f))`. Sweep 10 Hz → 20 kHz, first unloaded, then with 20× sort_v1.
- **Why:** Python is interpreted, and `time.sleep()` is a relative sleep that the scheduler can lengthen. This shows how fast and how precisely a high-level language can drive hardware.
- **What to expect:** accurate at low frequencies; above roughly the kHz range, interpreter overhead plus sleep granularity make the real frequency fall well below the setting (the knee). Under load, the knee moves lower and the wave gets visibly jittery, because the process is plain `SCHED_OTHER` and competes with 20 CPU hogs.
- **Record:** highest stable frequency (unloaded vs loaded), plus the expected-vs-measured plot.

### 7.3 Test C2 — C `blink_v7` (stock kernel, Week 1, step 4)

- **What:** C + pigpio, waiting with `clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME)` on an absolute deadline. The argument is the **half-period in ns** (`500000` = 1 kHz, `5000` = 100 kHz). Sweep 1 kHz → 500 kHz, unloaded then loaded.
- **Why:** compiled C removes the interpreter, and absolute deadlines prevent drift from accumulating. This shows how much better "the same idea in C" is than Python.
- **What to expect:** a much higher knee than Python (tens of kHz rather than single kHz). At very short half-periods, the wake-up latency measured by cyclictest (~10 µs typical, more in the tail) becomes comparable to the half-period itself, so the wave breaks down. Under load, it degrades because the process is still `SCHED_OTHER`.
- **Record:** highest stable frequency, unloaded vs loaded, plus the plot. `blink_v7` stops itself after 100 s, so read the scope within that time.

### 7.4 Test D1 — `test_rt_v16` interval sweep (RT kernel, Week 2, step 3)

- **What:** the real-time square-wave program. It sets itself to **`SCHED_FIFO` priority 49**, locks memory (`mlockall`), pre-faults its stack, then toggles GPIO 13 after a **busy-wait loop** of N iterations (the argument is a **loop count**, not Hz or µs). Sweep 5000 → 100.
- **Why:** this combines all the real-time techniques. It never sleeps, so it never waits to be rescheduled. It has RT priority, so normal processes cannot preempt it. Its memory is locked, so it never stalls on a page fault. This shows the best timing a user program can reach on Linux.
- **What to expect:** the handout says `test_rt_v16 1500` gives a stable **~60 kHz**. Appendix E reports ~91 kHz at 1000 on the TA's Pi. Frequency should rise roughly in inverse proportion to the loop count until the GPIO write time dominates (the knee). The process will show ~99–100% CPU on one core even when "unloaded"; that is the busy-wait, not a problem.
- **Priority 49** is chosen to be *below* the kernel's interrupt threads (priority 50 on PREEMPT_RT), so the program cannot starve device drivers.
- **Record:** frequency at each loop count, where the knee is, and whether 1500 ≈ 60 kHz on your board.

### 7.5 Test D2 — final tests 1 + 2: `test_rt_v16 2500`, unloaded vs loaded (RT, step 4)

- **What:** run `test_rt_v16 2500` with no load, then with 20× sort_v1. Record `chrt -p` of `test_rt_v16` (expect `SCHED_FIFO 49`) and of `sort_v1` (expect `SCHED_OTHER 0`).
- **Why:** this is the key RT demonstration. If the kernel and program are truly real-time, **the wave should look the same with and without load**. The SCHED_FIFO task always wins against the SCHED_OTHER load.
- **Record:** frequency and visible jitter in both conditions, the two `chrt` outputs, and scope screenshots.

### 7.6 Test D3 — final tests 3 + 4: `blink_v7`, unloaded vs loaded (RT, step 5)

- **What:** run the ordinary `blink_v7` on the RT kernel, with and without load, and record its `chrt` (expect `SCHED_OTHER 0`).
- **Why:** this is the control experiment. The RT kernel alone is not enough. A normal-priority, sleep-based program on an RT kernel still gets disturbed by load, because it competes in the normal time-sharing class. Comparing D2 vs D3 shows that **real-time behavior needs both an RT kernel and an RT-designed application** (priority + locked memory + appropriate waiting).
- **Record:** frequency and stability under load vs D2, plus the `chrt` output.

> 中文：D2 和 D3 是最关键的对比。`test_rt_v16`（FIFO 49、锁内存、忙等待）在满载下波形应该几乎不变；`blink_v7`（普通优先级、睡眠等待）在满载下会受影响。结论是：**实时效果 = RT 内核 + 按实时方式写的程序**，缺一不可。

### 7.7 Optional — `blink_v3.py` on the RT kernel (step 6)

Running the Python sweep on RT isolates the kernel's effect on the same program. Expect little change, because the Python process is still `SCHED_OTHER` and its overhead dominates.

### 7.8 Final chrt table (template, filled automatically)

| Test | Program | Load | Policy | Priority | Notes |
|---|---|---|---|---|---|
| Final 1 | test_rt_v16 2500 | none | SCHED_FIFO (expected) | 49 | |
| Final 2 | test_rt_v16 2500 | 20× sort_v1 | SCHED_FIFO (expected) | 49 | sort_v1: SCHED_OTHER / 0 |
| Final 3 | blink_v7 | none | SCHED_OTHER (expected) | 0 | |
| Final 4 | blink_v7 | 20× sort_v1 | SCHED_OTHER (expected) | 0 | |

Earlier evidence: in October, `../lab4_files/lab4_files_f26/c_tests/test2_chrt.txt` already recorded `test_rt_v16` as SCHED_FIFO/49 and `sort_v1` as SCHED_OTHER/0 on the RT kernel.

---

## 8. Conclusion (draft paragraph for the report)

> Using identical scripts on the same Raspberry Pi 4, we compared the stock Raspberry Pi OS kernel (6.18.50, fully preemptible `PREEMPT`) with our self-built PREEMPT_RT kernel (6.18.57-rt7). perf showed that the RT kernel does not change computational throughput: the unsorted loop took 9.37 s vs 9.41 s, and on both kernels sorting the data first reduced branch mispredictions about 880× and doubled IPC (0.73 → 1.68), making the loop 2.3× faster. cyclictest showed similar average wake-up latency (~11 µs) on both kernels. Under full four-core load, however, the RT kernel produced a markedly tighter tail: 380 vs 1,719 wake-ups later than 30 µs, 2 vs 20 later than 50 µs, and a 99.9th percentile of 24 µs vs 33 µs. Neither kernel exceeded 500 µs. The improvement is smaller than the handout suggests, because the modern stock kernel is already fully preemptible. We also observed that background GUI activity alone raised RT worst-case latency from 89 µs to 288 µs, which shows that real-time performance depends on the whole system, not only on the kernel. Oscilloscope measurements of the Python, C and real-time square-wave programs remain to be completed.

---

## 9. File map

| What | Where |
|---|---|
| This report and figures | `lab4_week2_rt/LAB4_FINAL_REPORT.md`, `lab4_week2_rt/report_figures/` |
| RT clean run (used) | `lab4_week2_rt/results/rt_20261130_163716/` |
| RT first run (discarded, background GUI) | `lab4_week2_rt/results/rt_20261130_152724/` |
| Stock run | `lab4_week1_stock/results/stock_20261130_161827/` |
| Auto-generated tables | `lab4_week2_rt/results/REPORT.md`, `ALL_RUNS.csv`, `hist_compare.csv` |
| Quick pipeline checks (not lab data) | `*_QUICK/`, `ALL_RUNS_QUICK.csv` |
| Kernel build logs | `lab4_files/patch.log`, `make.log`, `modules_install.log` |
| October archived data | `lab4_files/hist_stock_idle.txt`, `lab4_files/lab4_files_f26/c_tests/` |
| GitHub copy | `https://github.com/lilyyyds/test/tree/main/lab4` |
