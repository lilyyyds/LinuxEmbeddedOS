# ECE 5725 — Lab 2 Review & Oral Checkout Defense Guide
**Topic:** Polling vs. Event-Driven Callbacks (Linux `perf` Profiling), Capacitive Touchscreen Integration, and PyGame Interactive Graphics  
**Format:** Spoken English Explanation (Oral Checkout Scripts) with Bilingual Notes & Empirical Data

---

## 1. Quick Summary / Elevator Pitch (如何一句话总结 Lab 2)

### Spoken English (口语化表达):
> "In Lab 2, we tackled two core embedded challenges across two weeks. In Week 1, we expanded our control panel to 6 buttons on a breadboard and conducted low-level performance profiling using the Linux `perf stat` tool, proving that event-driven interrupt callbacks reduce CPU utilization from 99.1% in a tight polling loop down to just 6.0% without introducing input lag. In Week 2, we integrated the capacitive piTFT touchscreen with PyGame, implementing real-time 2D circular collision physics, a 2-level touch menu state machine with debounce filtering, and a fail-safe Bailout mechanism."

### 中文备忘:
> Lab 2 分两周：
> - **第一周：** 讲清楚**轮询（Polling）和中断回调（Callbacks）的本质区别**，用真实的 `perf` 实验数据狠狠震撼 TA（死循环占满 99.1% CPU，而回调只占 6% 且响应零延迟）；同时用 PyGame 写出一维反弹和二维弹性碰撞。
> - **第二周：** 在 piTFT 屏幕上搞定**电容触摸屏驱动**与 PyGame 交互，做出带双层状态机的触摸按键菜单（Start/Quit 进入 Pause/Faster/Slower/Back），解决触摸屏连击误触问题，并实现紧急退出（Bailout）。

---

## 2. Why Did We Do Lab 2? Purpose & Significance (实验目的与意义)

### Spoken English:
> "1. **The Cost of Busy-Waiting in Embedded Linux:** In resource-constrained embedded systems, wasting CPU cycles on empty polling loops burns battery power, generates excess heat, and starves critical background tasks. Lab 2 gave us quantitative, hardware-counter proof of why interrupt-driven architectures are mandatory.
> 2. **GUI Interaction & Input Debouncing:** Physical pushbuttons are reliable, but modern embedded devices require graphical touchscreens. We learned how to handle real-world touchscreen quirks—such as ghost clicks, paired press/release events, and menu overlap—while maintaining a stable 60 FPS animation loop."

### 中文备忘:
- **为什么要做系统性能分析（Profiling）？**  
  在嵌入式系统里，CPU 资源和电量是极其宝贵的。不能靠猜，必须用 Linux 底层的硬件计数器（Hardware Performance Counters）量化 CPU 周期、上下文切换和指令数。
- **为什么要触摸屏防抖和状态机？**  
  手指摸一次屏幕，触摸芯片会产生成百上千个中断信号，如果不做软件防抖，一次点击就会连点两次；换页菜单如果按钮位置重叠，点一下 Start 就会误触下一页的 Pause。

---

## 3. Hardware & Breadboard Details (硬件连接、电路与面包板细节)

```
                       Raspberry Pi Cobbler Breakout
                    +--------------------------------+
                    | 3V3 rail                       |
                    | GND rail --------------------+ |
                    | GPIO19 [Pin 35] ----[Button5]-+ |
                    | GPIO26 [Pin 37] ----[Button6]-+ |
                    +--------------------------------+
                                   |
                  (Insulation tubing on resistor leads)
```

### 1. Breadboard Wiring for Buttons 5 & 6 (面包板按键与绝缘套管):
- **Pins Used:** GPIO 19 and GPIO 26 were wired onto the breadboard using the Pi Cobbler breakout.
- **Button Functions:**
  - GPIO 19 $\rightarrow$ Fast Forward 30 seconds (`seek 30`)
  - GPIO 26 $\rightarrow$ Rewind 30 seconds (`seek -30`)
- **Crucial Circuit Detail — Resistor Lead Insulation (电阻引脚绝缘):**
  - Bare resistor wires and jumper leads on a breadboard can easily bend and touch adjacent metal rails, causing a direct short between 3.3V and GND.
  - We placed heat-shrink or plastic wire insulation over bare component leads to prevent physical contact shorts.
- **Circuit Configuration:** Connected from the GPIO pin, through the tactile switch, directly to the breadboard GND rail. The Broadcom internal pull-up resistor (`GPIO.PUD_UP`) maintains 3.3V when open and pulls to 0V when closed.

---

## 4. Performance Profiling Deep Dive: `perf` Experimental Results (实验核心数据解析)

During Week 1, we ran `perf stat python more_video_control_perf.py <interval>` and recorded the exact hardware counter metrics in `perf_results.txt`.

### Empirical Performance Comparison Table:
| Test Case / Mode | Polling Interval | CPUs Utilized | CPU Clock Cycles | Total Instructions | Context Switches | User CPU Time | System CPU Time |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Tight Polling Loop** | `None` (0 s) | **0.991 (99.1%)** | **18,262,027,514** | 17,984,087,248 | 784 | 7.33 s | 2.84 s |
| **Micro Polling** | `0.00002 s` (20 µs) | **0.429 (42.9%)** | **7,302,448,473** | 6,087,048,876 | **80,556** | 2.86 s | 1.69 s |
| **Short Polling** | `0.0002 s` (0.2 ms) | 0.234 (23.4%) | 2,893,968,572 | 2,405,564,730 | 31,289 | 1.56 s | 0.92 s |
| **Medium Polling** | `0.002 s` (2 ms) | 0.063 (6.3%) | 695,888,157 | 458,525,210 | 5,151 | 0.45 s | 0.23 s |
| **Coarse Polling** | `0.2 s` (200 ms) | 0.018 (1.8%) | 236,906,251 | 116,850,699 | 567 | 0.16 s | 0.04 s |
| **Interrupt Callback** | **Event-Driven** | **0.060 (6.0%)** | **584,638,310** | **312,668,194** | **17,904** | **0.13 s** | **0.56 s** |

### How to Explain This Table to the TA (如何用英文跟 TA 汇报这组数据):
> "Look at what happens across these configurations:
> 1. In the **tight polling loop (`None`)**, the Python interpreter never sleeps. It consumes **99.1% of a full CPU core**, executing over 18 billion instructions just repeatedly reading GPIO register values.
> 2. If we introduce a tiny sleep of **20 microseconds**, CPU utilization drops to 43%, but context switches explode to over **80,000 in 10 seconds**! The operating system kernel spends massive CPU time repeatedly swapping the Python process in and out of the run queue.
> 3. If we sleep for **0.2 seconds**, CPU usage falls to 1.8%, but this creates terrible user experience: the user can press and release a button within 150 ms and the Pi might miss it completely, or experience 200 ms of noticeable lag.
> 4. Finally, look at the **Callback implementation**: CPU utilization is only **6.0%**, user time is just 0.13 seconds, and because it is triggered directly by hardware edge interrupts, response time is instantaneous with **zero polling lag**. The main process sleeps cleanly using `GPIO.wait_for_edge`."

---

## 5. Code Walkthrough: What Each Script Does & How to Explain It (代码详解)

### 1. `more_video_control.py` (Polling 6 Buttons)
- **Location:** `lab2_files/more_video_control.py`
- Monitors pins 17, 22, 23, 27, 19, 26 in a continuous `while True` loop sleeping for 10 ms.
- Translates pin 19 to `seek 30\n` and pin 26 to `seek -30\n`.

### 2. `more_video_control_cb.py` (Event-Driven Callbacks)
- **Location:** `lab2_files/more_video_control_cb.py`
- **Key Code:**
  ```python
  def GPIO17_callback(channel):
      send("pause", "pause")

  def GPIO22_callback(channel):
      send("FWD 10", "seek 10")

  # Add hardware edge detection with 300ms bouncetime
  GPIO.add_event_detect(17, GPIO.FALLING, callback=GPIO17_callback, bouncetime=300)
  GPIO.add_event_detect(22, GPIO.FALLING, callback=GPIO22_callback, bouncetime=300)
  GPIO.add_event_detect(23, GPIO.FALLING, callback=GPIO23_callback, bouncetime=300)
  GPIO.add_event_detect(19, GPIO.FALLING, callback=GPIO19_callback, bouncetime=300)
  GPIO.add_event_detect(26, GPIO.FALLING, callback=GPIO26_callback, bouncetime=300)

  # Main thread sleeps until Quit button is pressed
  GPIO.wait_for_edge(27, GPIO.FALLING)
  send("QUIT", "quit")
  ```
- **How to explain it:**  
  > "Instead of polling in a loop, we register falling-edge event listeners using `GPIO.add_event_detect()`. The Linux kernel manages the interrupt handler. Notice `bouncetime=300`: this instructs the kernel to ignore any subsequent edge transitions on that pin for 300 ms, providing hardware-level debouncing. The main thread then executes `GPIO.wait_for_edge(27, GPIO.FALLING)`, which puts the process into a deep sleep state until the Quit button fires."

### 3. `two_collide.py` (PyGame Circular Collision Physics)
- **Location:** `lab2_files/pygame_programs_w1/two_collide.py`
- **Collision Physics Logic:**
  - Circles collide when the Euclidean distance between their centers is less than or equal to the sum of their radii:
    $$d = \sqrt{(x_1 - x_2)^2 + (y_1 - y_2)^2} \le r_1 + r_2$$
  - When a collision occurs, elastic reflection swaps velocity vectors along the collision normal.
  - Screen boundary reflection: When $x \le r$ or $x \ge 320 - r$, we invert the horizontal velocity ($v_x = -v_x$).

### 4. `control_two_collide.py` (Hierarchical 2-Level Touch UI)
- **Location:** `lab2_files/week2/control_two_collide.py`
- **State Machine Structure:**
  - **Level 1 Screen:**
    - `start_rect = Rect(35, 198, 110, 36)` $\rightarrow$ Starts the 2-ball collision animation.
    - `quit_rect = Rect(175, 198, 110, 36)` $\rightarrow$ Safely exits the application.
  - **Level 2 Screen (Animation Playing):**
    - `Pause` (Rect: 2, 199, 77, 35)
    - `Faster` (Rect: 82, 199, 77, 35) $\rightarrow$ Increases ball velocity multipliers.
    - `Slower` (Rect: 162, 199, 77, 35) $\rightarrow$ Decreases ball velocity multipliers.
    - `Back` (Rect: 242, 199, 76, 35) $\rightarrow$ Returns to Level 1.
- **How to explain the Disjoint Rectangles (互不重叠区域设计):**  
  > "A major problem with touch screens is that a finger press creates both a `MOUSEBUTTONDOWN` and `MOUSEBUTTONUP` event. If the 'Start' button in Level 1 occupied the exact same screen coordinates as the 'Pause' button in Level 2, tapping 'Start' would transition the screen and instantly trigger 'Pause'! We solved this by designing strictly disjoint bounding boxes across states and adding time-based tap debouncing."

---

## 6. Key Difficulties & How I Solved Them (实验踩坑与解决)

1. **Touch Screen "Double-Taps":**
   - *Issue:* Tapping a button once caused the state machine to toggle back and forth rapidly.
   - *Fix:* Added `if time.time() - last_tap > 0.3:` to enforce a 300 ms refractory period between registered touch events.
2. **PyGame Burning 100% CPU:**
   - *Issue:* Without a frame limiter, PyGame tries to render thousands of frames per second, pegging the CPU.
   - *Fix:* Added `app.clock.tick(60)` inside the main loop to cap rendering at a rock-solid 60 FPS, freeing CPU cycles.
3. **Emergency "Bailout" Mechanism:**
   - *Issue:* During early testing on the piTFT framebuffer, if a script hit a fatal bug, the screen would freeze on black, locking the user out of the terminal.
   - *Fix:* Configured a dedicated physical GPIO button (Pin 27) and keyboard interrupt handler (`Ctrl+C` / `Escape`) to catch all exceptions in a `finally:` block, restoring the terminal cursor and releasing GPIO pins.

---

## 7. TA Checkout Q&A / Defense Dialogue (口试与答辩必背问答)

### Q1: "Explain why CPU utilization was 99% in polling and only 6% with callbacks."
> **Spoken Answer:**  
> "In polling without a sleep delay, the CPU core is executing millions of instructions per second in an infinite loop, constantly querying the GPIO register even when no human is touching a button. In the callback model, we configure the hardware to generate an interrupt request (IRQ) when a falling voltage edge occurs. The Python thread is put to sleep by the kernel and consumes virtually zero CPU cycles until the hardware interrupt wakes it up."  
> *(中文要点：死循环在不断读取寄存器，占满核心；中断回调是硬件电平变化产生 IRQ，内核平时把线程挂起休眠，只有按下瞬间才唤醒。)*

### Q2: "In your perf results, why did the 20-microsecond polling test produce over 80,000 context switches?"
> **Spoken Answer:**  
> "A sleep interval of 20 microseconds is shorter than the standard Linux scheduler timeslice. When Python calls `time.sleep()`, the kernel suspends the thread, performs a context switch to save register states, and schedules another task or idle thread. 20 microseconds later, the timer fires, forcing another context switch to restore Python. Over 10 seconds, this constant thrashing resulted in 80,000 context switches, burning massive system CPU time in kernel scheduler overhead."  
> *(中文要点：20微秒比 Linux 时间片还短，系统不断在挂起进程、保存寄存器、切换其他任务、唤醒进程之间疯狂反复横跳，调度开销极大。)*

### Q3: "What does the `bouncetime=300` parameter do in `GPIO.add_event_detect`?"
> **Spoken Answer:**  
> "It is a hardware interrupt debounce window. When a tactile button is clicked, physical switch chatter produces dozens of rapid edge transitions over 5 to 10 milliseconds. Setting `bouncetime=300` tells the GPIO kernel driver to ignore any additional falling edges on that pin for 300 milliseconds after the initial trigger, preventing duplicate event callbacks."  
> *(中文要点：中断防抖时间窗口。按下按键瞬间有机械杂波，内核在首次触发后的 300ms 内屏蔽所有边缘信号。)*

### Q4: "How does `two_collide.py` determine if two circular balls have collided?"
> **Spoken Answer:**  
> "We calculate the distance between the two center coordinates using the Pythagorean theorem: $\Delta x^2 + \Delta y^2$. If that value is less than or equal to the square of the sum of their radii $(r_1 + r_2)^2$, the circles are physically intersecting. We then calculate the collision normal vector to reflect their velocities elastically."  
> *(中文要点：两圆心欧氏距离小于等于半径之和。用勾股定理求距离平方判断相撞，并沿碰撞法向量反转速度。)*

### Q5: "What is the Bailout button and why is it essential when programming the piTFT?"
> **Spoken Answer:**  
> "When running PyGame directly on the Linux framebuffer (`/dev/fb1`), mouse cursors are hidden and standard window title bars don't exist. If the Python script enters an unhandled infinite loop or freezes, the user has no mouse or close button to exit, leaving the Pi unresponsive. A physical Bailout button provides a hardware-level safety net to forcefully terminate the process, call `pygame.quit()`, and return the framebuffer to the Linux console."  
> *(中文要点：全屏跑在 fb1 帧缓冲区没有鼠标和关闭窗口按钮。一旦程序卡死屏幕就黑了，物理按键紧急逃生（Bailout）能强制杀掉进程并恢复控制台。)*
