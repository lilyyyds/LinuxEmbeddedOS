# ECE 5725 — Lab 1 Review & Oral Checkout Defense Guide
**Topic:** Embedded Linux Bring-Up, piTFT Display Driver Configuration, and Inter-Process Communication (IPC)  
**Format:** Spoken English Explanation (Oral Checkout Scripts) with Bilingual Notes & Circuit Details

---

## 1. Quick Summary / Elevator Pitch (如何一句话总结 Lab 1)

### Spoken English (口语化表达):
> "In Lab 1, I brought up the Raspberry Pi 4 hardware, assembled the protective case and the 2.8-inch piTFT display, configured the Raspbian Linux operating system and SPI display drivers, and built an asynchronous Inter-Process Communication pipeline using a Linux Named Pipe (FIFO). My Python script reads four physical pushbuttons configured with internal pull-up resistors and sends slave commands into the FIFO to control video playback on MPlayer rendered directly to the framebuffer."

### 中文备忘:
> Lab 1 的核心就是两件事：**硬件 Bring-Up**（装机、接排线、配置屏幕驱动 `/dev/fb1`）和 **Linux 进程间通信（IPC）**（用 Python 读取 4 个物理按键，通过 Named Pipe / FIFO 控制后台运行的 MPlayer 视频播放）。

---

## 2. Why Did We Do Lab 1? Purpose & Significance (实验目的与意义)

### Spoken English:
> "The primary purpose of Lab 1 was twofold:
> 1. **Hardware Bring-Up & Embedded Safety:** In real-world embedded engineering, you rarely get a pre-configured system. We learned how to properly assemble unkeyed 40-pin GPIO breakout cables without causing short circuits, practice ESD (electrostatic discharge) safety, and configure Linux kernel device-tree overlays for SPI-based display hardware.
> 2. **Process Decoupling via Unix IPC:** If we wrote a single monolithic program that handled both video decoding and button reading, any frame drop or decode lag in the video player would freeze the button inputs. By using a Linux Named Pipe (FIFO), we decoupled the user-input controller from the media engine. They run as independent processes communicating cleanly through the virtual filesystem."

### 中文备忘:
- **为什么不把视频播放和按键检测写进同一个 Python 脚本？**  
  因为视频解码非常耗费 CPU，如果写在一个程序里，一旦视频掉帧或卡顿，按键就会失灵。使用 FIFO 管道，Python 只管按键，MPlayer 只管解码，两者解耦（Decoupled），互不影响。
- **安全第一：** 树莓派 40-pin 排线没有防呆卡槽（Not keyed），一旦插反通电就会烧毁芯片，必须在断电状态下对照引脚图并请 TA 检查。

---

## 3. Hardware & Circuit Details (硬件连接、电路与面包板细节)

```
        Raspberry Pi 4B (40-Pin Header)
      +-----------------------------------+
      | 3.3V  [ 1] [ 2]  5.0V             |
      | SDA   [ 3] [ 4]  5.0V             |
      | SCL   [ 5] [ 6]  GND ------------+ 
      |       ...                         |
      | GPIO17[11] [12]  GPIO18           |
      | GPIO27[13] [14]  GND              |
      | GPIO22[15] [16]  GPIO23           |
      +-----------------------------------+
             |       |       |       |
             v       v       v       v
      +-----------------------------------+
      |         piTFT 2.8" Board          |
      |  [Btn 1]  [Btn 2]  [Btn 3] [Btn 4]|
      |  GPIO17   GPIO22   GPIO23  GPIO27 |
      |  (Pause)  (+10s)   (-10s)  (Quit) |
      +-----------------------------------+
```

### 1. The 40-Pin Ribbon Cable (40 针排线接法):
- **Unkeyed Header (无防呆缺口):** The ribbon cable connectors can be plugged in backwards if you're not careful. The stripe on the ribbon cable indicates **Pin 1**. Pin 1 must line up with Pin 1 on both the Raspberry Pi header and the piTFT connector.
- **ESD Precaution (静电防护):** Assembled on grounded anti-static mats. The bottom half of the plastic case was installed on the Pi to protect bottom solder joints from accidental shorts against bench surfaces.

### 2. Physical Pushbuttons & Internal Pull-Up Resistors (按键与上拉电阻原理):
- Four tactile buttons are hardwired on the edge of the piTFT board:
  - **Button 1 -> GPIO 17** (Pause / Resume)
  - **Button 2 -> GPIO 22** (Fast Forward 10s: `seek 10`)
  - **Button 3 -> GPIO 23** (Rewind 10s: `seek -10`)
  - **Button 4 -> GPIO 27** (Quit MPlayer & Exit)
- **Why Pull-Up Resistors (`GPIO.PUD_UP`)?**
  - **The Problem:** If a pin is just connected to a button that goes to ground, when the button is NOT pressed, the pin is connected to nothing—it is **floating**. An antenna-like floating pin randomly reads HIGH or LOW due to ambient electromagnetic noise.
  - **The Solution:** We activate the internal pull-up resistor inside the Broadcom SoC (`pull_up_down=GPIO.PUD_UP`). This weakly connects the input pin to 3.3V.
  - **Active-Low Logic (低电平有效):**
    - Button unpressed $\rightarrow$ pin is pulled to **HIGH (3.3V)**.
    - Button pressed $\rightarrow$ pin connects directly to **GND (0V, LOW)**.
    - Detection condition in code: `if not GPIO.input(pin):`.

### 3. Display & Framebuffer Architecture (屏幕与帧缓冲区原理):
- **Display Controller:** ILI9341 controller driven via high-speed SPI bus (`dtparam=spi=on`).
- **Framebuffer Devices (`/dev/fb*`):**
  - `/dev/fb0`: Represents the primary display (the HDMI port when a monitor is attached).
  - `/dev/fb1`: Represents the secondary display (the 2.8-inch piTFT screen).
- **Direct Framebuffer Testing:**
  - `cat /dev/urandom > /dev/fb1`: Fills the piTFT with static white noise, confirming raw kernel framebuffer access without any X11 or desktop overhead.
  - `sudo fbi -T 2 -d /dev/fb1 -noverbose -a image.jpg`: Renders an image directly to the framebuffer.

---

## 4. Code Walkthrough: What Each Script Does & How to Explain It (代码详解)

### 1. `fifo_test.py`
- **Location:** `lab1_files/py_tests/fifo_test.py`
- **What it does:** Tests the basic functionality of creating and writing to a named pipe before integrating MPlayer.
- **How to explain it:**  
  > "This was our smoke test for IPC. We created a named pipe using `os.mkfifo` and verified that we could write string messages into it from one terminal while reading them with `cat video_fifo` in another terminal."

### 2. `one_button.py` & `four_buttons.py`
- **Location:** `lab1_files/one_button.py` and `lab1_files/four_buttons.py`
- **Key Code:**
  ```python
  import RPi.GPIO as GPIO
  import time

  GPIO.setmode(GPIO.BCM)
  GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_UP)

  while True:
      time.sleep(0.01)
      if not GPIO.input(17):
          print("Button 17 has been pressed")
          time.sleep(0.3)  # Software debounce
  ```
- **How to explain it:**  
  > "These scripts established our baseline button reading. We set up BCM pin numbering and configured internal pull-up resistors. Notice the `time.sleep(0.3)` delay after detecting a press: that is a simple software debounce filter. When mechanical button contacts close, they physically bounce for several milliseconds. The 300 ms sleep prevents a single physical tap from triggering multiple press events."

### 3. `video_control.py` (The Core Controller)
- **Location:** `lab1_files/video_control.py`
- **Key Code:**
  ```python
  import RPi.GPIO as GPIO
  import time
  import sys

  GPIO.setmode(GPIO.BCM)
  for pin in [17, 22, 23, 27]:
      GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

  fifo = open("/home/pi/lab1_files/video_fifo", "w")

  while True:
      time.sleep(0.01)
      if not GPIO.input(17):
          fifo.write("pause\n")
          fifo.flush()
          time.sleep(0.3)
      if not GPIO.input(22):
          fifo.write("seek 10\n")
          fifo.flush()
          time.sleep(0.3)
      if not GPIO.input(23):
          fifo.write("seek -10\n")
          fifo.flush()
          time.sleep(0.3)
      if not GPIO.input(27):
          fifo.write("quit\n")
          fifo.flush()
          fifo.close()
          GPIO.cleanup()
          sys.exit()
  ```
- **How to explain it:**  
  > "In `video_control.py`, we open the named pipe in write mode. Notice the `fifo.flush()` call after every command: in Python, standard file I/O is buffered. Without `flush()`, the command would sit in user-space buffer memory and MPlayer wouldn't receive it immediately. When button 27 is pressed, we send `quit`, close the file descriptor, execute `GPIO.cleanup()` to return the pins to high-impedance safe states, and cleanly exit."

### 4. `start_video.sh` (The Master Shell Script)
- **Location:** `lab1_files/start_video.sh`
- **Key Code:**
  ```bash
  python video_control.py & sudo mplayer -vo fbdev2:/dev/fb1 -framedrop -slave -input file=/home/pi/lab1_files/video_fifo /home/pi/bigbuckbunny320p.mp4
  ```
- **How to explain it:**  
  > "This launcher script glues the two processes together. The ampersand (`&`) launches `video_control.py` as a background process so the shell does not block. Then, we launch MPlayer with three critical flags:
  > - `-vo fbdev2:/dev/fb1`: Routes video rasterization directly to the piTFT framebuffer.
  > - `-framedrop`: Drops frames if the CPU cannot keep up with audio sync.
  > - `-slave -input file=...`: Tells MPlayer to accept plain-text line-delimited commands from our FIFO."

---

## 5. Key Difficulties & How I Solved Them (实验踩坑与解决)

1. **FIFO Deadlock on Open:**
   - *Issue:* Opening a FIFO in write mode (`open(..., "w")`) in Unix blocks until another process opens it in read mode. If you run `video_control.py` before MPlayer starts, it hangs.
   - *Fix:* Ensure MPlayer is launched concurrently or run the Python script in the background right before MPlayer opens the input file in `start_video.sh`.
2. **Missing `fifo.flush()`:**
   - *Issue:* Buttons were pressed, but MPlayer did not react until multiple presses piled up.
   - *Fix:* Added `fifo.flush()` after every write to bypass I/O buffer delay and force immediate transmission through the pipe.
3. **Screen Orientation:**
   - *Issue:* The video initially played rotated sideways.
   - *Fix:* Adjusted the device-tree overlay parameters in `/boot/firmware/config.txt` to specify `rotate=90`.

---

## 6. TA Checkout Q&A / Defense Dialogue (口试与答辩必背问答)

### Q1: "Why did you use a Named Pipe (FIFO) instead of putting everything into a single Python script?"
> **Spoken Answer:**  
> "Using a Named Pipe follows the Unix philosophy of building modular, decoupled programs. MPlayer is a complex, optimized C program that already handles video and audio decoding. By using a FIFO, Python handles the low-speed GPIO event polling without having to manage media codecs, and MPlayer reads commands via standard file descriptors without knowing anything about GPIO hardware. If one process slows down, it doesn't crash the other."  
> *(中文要点：模块化解耦，MPlayer 是高效 C 程序，Python 只管按键，通过标准文件描述符通信，避免多线程 GIL 争用与卡顿。)*

### Q2: "What is an internal pull-up resistor, and what happens if you forget `pull_up_down=GPIO.PUD_UP`?"
> **Spoken Answer:**  
> "An internal pull-up connects the input pin to 3.3V through an internal resistor inside the SoC. Because our physical button connects the pin to Ground when pressed, the pull-up establishes a clean default state of HIGH (3.3V) when unpressed. If we omit the pull-up, the pin is left floating in high impedance. Ambient electromagnetic noise would cause the pin voltage to float unpredictably, triggering false button presses."  
> *(中文要点：上拉电阻提供默认 3.3V 高电平。不加就会悬空，引脚变成天线接收杂波，导致按键疯狂误触发。)*

### Q3: "What is `/dev/fb1` versus `/dev/fb0`?"
> **Spoken Answer:**  
> "These are Linux framebuffer device nodes in the `/dev` filesystem. `/dev/fb0` is the primary display framebuffer, typically assigned to the HDMI monitor. `/dev/fb1` is the secondary framebuffer assigned to our 2.8-inch piTFT screen driven over SPI. MPlayer uses the `-vo fbdev2:/dev/fb1` driver to render video pixels directly into the piTFT's memory buffer without needing an X11 window server."  
> *(中文要点：fb0 是 HDMI 显示器，fb1 是 SPI 接口的 piTFT 液晶屏。fbdev2 驱动直接把像素写进显存，无需桌面环境。)*

### Q4: "What does `time.sleep(0.3)` do after detecting a button press?"
> **Spoken Answer:**  
> "It acts as a software debounce filter. When mechanical metal contacts inside a tactile switch close, they physically bounce for several milliseconds, creating rapid voltage oscillations. Without a debounce delay, a single human button press would look like ten rapid clicks, causing MPlayer to toggle pause on and off repeatedly."  
> *(中文要点：软件防抖。机械按键闭合时有数毫秒的机械弹性抖动，加 0.3 秒延迟防止一次按压被识别成多次。)*

### Q5: "What does the `&` operator do in your `start_video.sh` script?"
> **Spoken Answer:**  
> "The ampersand runs `video_control.py` in the background as a separate asynchronous subshell process. This allows the shell script to immediately proceed to the next command, which launches MPlayer in the foreground. Both processes run concurrently."  
> *(中文要点：后台运行符号，让 Python 脚本在后台跑，Shell 继续向下执行在前台拉起 MPlayer。)*
