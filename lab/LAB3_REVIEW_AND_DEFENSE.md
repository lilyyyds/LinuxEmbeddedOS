# ECE 5725 — Lab 3 Review & Oral Checkout Defense Guide
**Topic:** Autonomous Mobile Robot Platform, TB6612FNG H-Bridge Motor Control, Software PWM, Touch GUI Dashboard, and Headless Untethered Boot  
**Format:** Spoken English Explanation (Oral Checkout Scripts) with Bilingual Notes & Circuit Schematics

---

## 1. Quick Summary / Elevator Pitch (如何一句话总结 Lab 3)

### Spoken English (口语化表达):
> "In Lab 3, we built an autonomous, untethered mobile robot from scratch. In Week 1, we interfaced two DC gear motors to the Raspberry Pi using a Toshiba TB6612FNG dual H-bridge motor driver, generating 50 Hz software PWM signals to control wheel speed and direction with defensive braking delays to protect against inductive back-EMF. In Week 2, we designed an interactive touch dashboard (`rolling_control.py`) on the piTFT that solved a 180-degree coordinate inversion issue, and programmed an autonomous timed maneuvering sequence (`run_test.py`) that boots automatically on power-up, allowing the robot to navigate completely untethered from all external cables."

### 中文备忘:
> Lab 3 是软硬件机电结合的大综合：
> - **第一周：** 把树莓派接到 **TB6612FNG 双 H 桥电机驱动芯片** 上，用 50 Hz 软件 PWM 调速。核心重点是**共地（Common Ground）**、1kΩ 限流电阻保护引脚、以及换向时先刹车 20ms 防止反电动势击穿芯片。
> - **第二周：** 把小车底盘装好，做 piTFT 触摸屏控制面板（重点解决触摸屏与显示屏 180 度反转 `(319-x, 239-y)`），并写出按时间循序前进/后退/旋转的状态机。最后配置开机自启动，拔掉所有电线网线，实现**真正的脱机自主行驶**。

---

## 2. Why Did We Do Lab 3? Purpose & Significance (实验目的与意义)

### Spoken English:
> "1. **Cyber-Physical Systems & Motor Protection:** Microcontrollers and SoCs cannot drive heavy inductive loads directly. Lab 3 taught us how to safely bridge high-current motor circuits (5V to 6V, drawing up to 1 Ampere) with sensitive low-voltage digital logic (3.3V, limited to 16 mA), while using defensive software to prevent voltage spikes.
> 2. **Modular Software Re-use:** Rather than re-inventing motor drivers at every step, we engineered `two_wheel.py` as a reusable library module, which we directly imported into both the manual touch dashboard and the autonomous driving script.
> 3. **True Embedded Autonomy:** An embedded system that requires a monitor, keyboard, and wall power is not truly embedded. We learned how to handle headless Linux boot sequences, unsetting display environment variables, and capturing boot logs."

### 中文备忘:
- **为什么要做电机驱动？**  
  树莓派引脚只能输出 3.3V 和 16mA，而电机需要 5~6V 和高达 1A 的启动电流。直接连树莓派会瞬间烧毁主控芯片，必须使用 H 桥实现动力电源与控制逻辑的隔离。
- **模块化软件复用：** `two_wheel.py` 封装了所有底层引脚配置、消抖和安全逻辑，后面的触摸屏控制和全自动循迹直接 `import two_wheel as tw` 复用。
- **脱机自主性：** 真正的嵌入式设备必须脱离电源插座和显示器独立运行。

---

## 3. Hardware & Circuit Details (硬件连接、电路与面包板细节 — 必考核心)

```
       Battery Pack (5V - 6V)                      Raspberry Pi 4B
       +--------------------+                     +---------------+
       | (+) V_Motor -------+-----> [VM]          | 3.3V ---------> [VCC]
       | (-) GND -----------+--+--> [GND] <-------+ GND           |
       +--------------------+  |   +------------+ |               |
                               |   |  TB6612FNG | | GPIO 4  ------> [PWMA]
                               |   |  H-Bridge  | | GPIO 5  ------> [AIN1]
                               +-->| [GND]      | | GPIO 6  ------> [AIN2]
                                   |            | |               |
    [Left Motor] <-----------------| [AO1, AO2] | | GPIO 16 -----> [PWMB]
    [Right Motor]<-----------------| [BO1, BO2] | | GPIO 20 -----> [BIN1]
                                   | [STBY] <---+-- GPIO 21 -----> [BIN2]
                                   +------------+ | (or 3.3V)     |
                                                  +---------------+
```

### 1. TB6612FNG Dual H-Bridge Pinout & Wiring (驱动芯片接线):
- **Motor Power ($V_M$):** Connected to external 4xAA battery pack (~5V–6V).
- **Logic Power ($V_{CC}$):** Connected to Raspberry Pi **3.3V rail**.
- **Standby Pin ($STBY$):** Must be pulled HIGH to 3.3V (or tied to a GPIO) to take the chip out of shutdown mode.
- **Left Motor (Channel A):**
  - `PWMA` $\rightarrow$ GPIO 4 (PWM speed carrier)
  - `AIN1` $\rightarrow$ GPIO 5 (Direction bit 1)
  - `AIN2` $\rightarrow$ GPIO 6 (Direction bit 2)
- **Right Motor (Channel B):**
  - `PWMB` $\rightarrow$ GPIO 16 (PWM speed carrier)
  - `BIN1` $\rightarrow$ GPIO 20 (Direction bit 1)
  - `BIN2` $\rightarrow$ GPIO 21 (Direction bit 2)

### 2. The #1 TA Checkout Question: Why MUST RPi GND and Battery GND Be Tied Together? (为什么必须共地):
> **Spoken English (Perfect Answer):**  
> "Voltage is an electrical potential difference relative to a reference point. The GPIO logic signals from the Raspberry Pi (HIGH at 3.3V, LOW at 0V) tell the H-bridge when to turn on its internal MOSFET gates. If the battery ground and Raspberry Pi ground are not connected, there is no shared reference point and no complete circuit loop for the signal current. The H-bridge would see floating, indeterminate voltages, resulting in erratic motor behavior or failure to switch."
> *(中文要点：电压是相对电势差。如果没有共地，信号就没有回路，H 桥芯片的栅极看到的输入电平就是悬空的杂波，根本无法正常触发。)*

### 3. Current-Limiting Resistor on LED Pin (1kΩ 限流电阻的作用):
- In Step 1, when testing PWM with an LED on GPIO 26, we wired a **1 kΩ resistor in series with the LED**:
  - Without a resistor, a forward-biased LED acts like a near-short circuit, trying to pull infinite current.
  - The forward voltage of a red LED is $V_f \approx 2.0\text{V}$.
  - Current drawn: $I = \frac{V_{GPIO} - V_f}{R} = \frac{3.3\text{V} - 2.0\text{V}}{1000\ \Omega} = 1.3\text{ mA}$.
  - This safely protects the Raspberry Pi GPIO pin, which has a recommended maximum current draw of 16 mA.

### 4. TB6612FNG Direction Logic Truth Table (控制真值表):
| IN1 | IN2 | PWM | Motor State / Action | Physical Meaning |
| :---: | :---: | :---: | :--- | :--- |
| **HIGH** | **LOW** | PWM | **Clockwise (Forward)** | High side switches connect VM to Motor+ |
| **LOW** | **HIGH** | PWM | **Counter-Clockwise (Reverse)** | Polarity flipped across motor coils |
| **LOW** | **LOW** | **HIGH** | **Short Brake (Fast Stop)** | Low-side FETs short motor leads, braking via back-EMF |
| **LOW** | **LOW** | **LOW** | **Coast (Standby)** | High-impedance disconnect, spins down freely |

---

## 5. Code Walkthrough: What Each Script Does & How to Explain It (代码详解)

### 1. `two_wheel.py` (Core Motor Driver Library)
- **Location:** `lab3_files/two_wheel.py`
- **Defensive Reversal Protection (换向保护机制):**
  ```python
  def set_motor(pwm, in1, in2, direction):
      pwm.ChangeDutyCycle(0)           # Cut PWM first
      if direction == "STOP":
          GPIO.output(in1, GPIO.LOW)
          GPIO.output(in2, GPIO.LOW)
          pwm.ChangeDutyCycle(100)     # Active short brake
      else:
          time.sleep(0.02)             # 20ms deadband braking delay
          if direction == "CW":
              GPIO.output(in1, GPIO.HIGH)
              GPIO.output(in2, GPIO.LOW)
          elif direction == "CCW":
              GPIO.output(in1, GPIO.LOW)
              GPIO.output(in2, GPIO.HIGH)
          pwm.ChangeDutyCycle(DUTY)
  ```
- **How to explain it:**  
  > "Notice the 20-millisecond sleep: when a motor is spinning forward, its coils generate inductive back-EMF. If you abruptly slam the H-bridge into reverse, the back-EMF adds to the supply voltage, causing massive current spikes that can fry the driver chip and strip the plastic gearbox teeth. By zeroing the PWM and waiting 20 ms, we safely brake the motor before applying reverse voltage."

- **STOP Priority & Debounce Logic:**
  - Uses `time.monotonic()` with `DEBOUNCE_TIME = 0.05` (50 ms) to debounce all 6 control buttons.
  - If a user presses `CW` and `CCW` simultaneously, or holds the `STOP` button, the function strictly resolves to `"STOP"`.

### 2. `rolling_control.py` (piTFT Touchscreen Control Dashboard)
- **Location:** `lab3_files/week2/rolling_control.py`
- **History Queue:** Uses `collections.deque([('STOP', 0)] * 3, maxlen=3)` to keep track of the last three motor commands and their timestamps.
- **The 180-Degree Coordinate Inversion Fix:**
  ```python
  tap = (319 - x, 239 - y)  # Invert raw coordinates
  ```
- **How to explain this to the TA:**  
  > "The physical capacitive digitizer on the piTFT was mounted with its origin inverted relative to the landscape orientation configured in the display framebuffer. A touch at the visual top-right was registering at the hardware bottom-left. By transforming `tap = (319 - x, 239 - y)`, our touch collision detection precisely matches the on-screen rendered buttons."

- **Stateful Panic Button:**
  - Tapping **STOP**: Saves current motor directions in `saved = dict(state)`, halts both motors, and changes button text to green **RESUME**.
  - Tapping **RESUME**: Restores the exact saved motor directions and changes button back to red **STOP**.

### 3. `run_test.py` & `run_test.sh` (Autonomous Headless Navigation)
- **Location:** `lab3_files/week2/run_test.py` and `run_test.sh`
- **Timed State Machine Sequence:**
  ```python
  L_FWD, R_FWD = 'CW', 'CCW'       # Mirrored mounting!
  REV = {'CW': 'CCW', 'CCW': 'CW'}
  SEQUENCE = [
      ('Forward',     2, L_FWD,      R_FWD),
      ('Stop',        1, 'STOP',     'STOP'),
      ('Backward',    2, REV[L_FWD], REV[R_FWD]),
      ('Stop',        1, 'STOP',     'STOP'),
      ('Pivot Left',  2, REV[L_FWD], R_FWD),
      ('Stop',        1, 'STOP',     'STOP'),
      ('Pivot Right', 2, L_FWD,      REV[R_FWD]),
      ('Stop',        1, 'STOP',     'STOP'),
  ]
  ```
- **Differential Steering Dynamics:**
  - Left wheel and Right wheel face opposite directions! Therefore, driving straight forward requires Left wheel Clockwise (`CW`) and Right wheel Counter-Clockwise (`CCW`).
  - Pivot Left: Left wheel reverses, Right wheel drives forward.
- **Why Unset `DISPLAY`?**
  ```python
  os.environ.pop('DISPLAY', None)
  ```
  - If you SSH into the Pi using MobaXterm, the system sets `DISPLAY=localhost:10.0`. When running at boot without SSH, PyGame crashes trying to connect to a non-existent X11 server. Removing `DISPLAY` forces PyGame to render locally to the piTFT framebuffer `/dev/fb1`.

- **Autostart Shell Script (`run_test.sh`):**
  ```bash
  #!/bin/bash
  sleep 10
  cd /home/pi/lab3_files/week2
  /usr/bin/python3 /home/pi/lab3_files/week2/run_test.py >> /home/pi/lab3_files/week2/boot.log 2>&1
  ```
  - Sleeps 10 seconds to allow kernel drivers and SPI to fully initialize.
  - Redirects all standard output and errors (`>> boot.log 2>&1`) for headless debugging.

---

## 6. Key Difficulties & How I Solved Them (实验踩坑与解决)

1. **Robot Spinning in Circles When Told to Go Forward:**
   - *Issue:* Motors on opposite sides of the chassis face opposite directions. Giving both motors "CW" makes one push forward and one pull backward.
   - *Fix:* Configured `L_FWD = 'CW'` and `R_FWD = 'CCW'` in software so that straight motion commands rotate wheels in opposing polarities.
2. **PyGame Crash on Boot:**
   - *Issue:* Script failed silently when booting headless without a monitor.
   - *Fix:* Checked `boot.log` and saw `error: XDG_RUNTIME_DIR is invalid` / display connection errors. Solved by calling `os.environ.pop('DISPLAY', None)` in Python before importing PyGame modules.
3. **Low-Speed Motor Stalling:**
   - *Issue:* At duty cycles below 35%, the motors hummed but wheels didn't turn due to static friction in the gearbox.
   - *Fix:* Maintained PWM duty cycles at 50% for half-speed and 99% for full-speed maneuvers.

---

## 7. TA Checkout Q&A / Defense Dialogue (口试与答辩必背问答)

### Q1: "Why do we use the TB6612FNG H-bridge instead of connecting the motors directly to the Pi's GPIO pins?"
> **Spoken Answer:**  
> "A Raspberry Pi GPIO pin can only supply 3.3 volts and roughly 16 milliamps of current. These DC gearmotors require 5 to 6 volts and draw between 200 mA under light load and over 1 Ampere at stall. Attempting to power a motor directly from a GPIO pin would instantly destroy the Broadcom SoC. The TB6612FNG provides high-current MOSFET H-bridges that isolate the sensitive digital logic from the high-power motor circuit."  
> *(中文要点：树莓派引脚上限 16mA，电机启动需要 1A。直连会直接烧穿 SoC。H 桥芯片充当功率放大与电气隔离。)*

### Q2: "What is back-EMF and why is it dangerous to motors and circuits?"
> **Spoken Answer:**  
> "When a DC motor spins, its spinning coils in a magnetic field act as an electrical generator, producing an opposing voltage known as back-Electromotive Force (back-EMF). If you instantly switch a motor from forward to reverse, the back-EMF adds to the applied supply voltage. This creates huge voltage spikes and massive stall currents that can exceed the H-bridge's breakdown voltage and damage mechanical gears. We protect against this by forcing PWM to zero and inserting a 20 ms braking delay before reversing."  
> *(中文要点：电机旋转时是发电机，产生反电动势。突然反转会导致反电动势与供电电压叠加，产生数倍大电流击穿芯片。我们在换向前加 20ms 制动死区消纳电能。)*

### Q3: "Explain why your script transforms touch coordinates using `tap = (319 - x, 239 - y)`."
> **Spoken Answer:**  
> "The LCD screen resolution is 320 by 240 pixels. Because the capacitive touch sensor digitizer is physically mounted inverted relative to the landscape orientation configured in our Linux framebuffer, raw touch coordinates were 180 degrees out of phase. A touch at $(x, y)$ was reported as $(319 - x, 239 - y)$. We performed this affine transformation in software to align the touch hitbox with the visual UI buttons."  
> *(中文要点：电容触摸芯片与 LCD 屏幕物理安装反向 180 度。在软件里把 (x, y) 映射为 (319-x, 239-y)，让触控点与屏幕按键位置完全重合。)*

### Q4: "How does your robot navigate autonomously without any keyboard, mouse, or network connection?"
> **Spoken Answer:**  
> "We programmed an autonomous timed state machine inside `run_test.py` that steps through an array of motions: forward, stop, backward, pivot left, and pivot right. To run untethered, the script is launched on system boot via `run_test.sh` in background mode, powered entirely by an onboard 5V battery pack. We unset the `DISPLAY` environment variable so PyGame binds directly to the local framebuffer without requiring X11 or an SSH session."  
> *(中文要点：通过状态机定时数组驱动不同转向；移动电源供电；脚本在开机时通过后台启动；清除 DISPLAY 变量强制渲染本地屏幕，实现脱离网线显示器全自动运行。)*
