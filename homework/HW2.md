# Homework 2

### 1. Linux pipe vs. FIFO

A Linux pipe and a FIFO both provide a byte-stream communication channel between processes. The main difference is how they are created and accessed.

A normal pipe is unnamed. It is usually created by the shell using the `|` operator or by a program using the `pipe()` system call. It is most commonly used to connect related processes, such as:

```bash
ls | grep ".py"
```

A FIFO, or named pipe, has a pathname in the file system and is normally created using `mkfifo`. Any process with the proper permissions can open the FIFO by its filename. Once a pipe or FIFO has been opened, their I/O behavior is essentially the same.

The important advantage of a FIFO is that **two unrelated processes can communicate through a known filename even if they were started independently**. This is what we used in Lab 1: `video_control.py` and `mplayer` were separate processes, but both knew the pathname of `video_fifo`.

---

### 2. GPIO pins used by the Adafruit 2.8-inch capacitive piTFT

The capacitive 2.8-inch piTFT uses the Raspberry Pi's hardware **SPI** interface for the display and **I2C** for the capacitive touchscreen. Adafruit also specifies GPIO24 and GPIO25 for display control.

| BCM GPIO | Physical pin | Function for piTFT |
|---|---:|---|
| GPIO2 | 3 | SDA1 — I2C data for capacitive touchscreen |
| GPIO3 | 5 | SCL1 — I2C clock for capacitive touchscreen |
| GPIO10 | 19 | MOSI — SPI data from RPi to display |
| GPIO9 | 21 | MISO — SPI data from peripheral to RPi |
| GPIO11 | 23 | SCLK — SPI clock |
| GPIO8 | 24 | CE0 — SPI chip select |
| GPIO24 | 18 | TFT reset/control |
| GPIO25 | 22 | TFT Data/Command control |

GPIO24 and GPIO25 are used as additional display-control signals; Adafruit's SPI display wiring uses GPIO24 for reset and GPIO25 for the Data/Command signal.

The piTFT board also has four optional physical button locations connected to:

- GPIO17
- GPIO22
- GPIO23
- GPIO27

These four GPIOs are **not required by the LCD/touchscreen itself**; they are available for the four tactile buttons. This is why we were able to use them for Pause, Forward, Backward, and Quit in Lab 1. Adafruit documents these four button GPIOs on the 2.8-inch PiTFT family.

The capacitive version can also optionally use GPIO18 for backlight PWM control if the corresponding jumper is soldered, but this is not required for normal piTFT operation.

---

### 3. GPIO pins available on the Raspberry Pi 4 Model B

The Raspberry Pi 4 Model B exposes GPIO0 through GPIO27 on its 40-pin connector, for a total of 28 GPIO signals. However, GPIO0 and GPIO1 are normally reserved for the HAT ID EEPROM interface, so for ordinary projects I would treat **GPIO2 through GPIO27 as the practical maximum general-purpose set**, giving 26 GPIO pins.

Thus, the practical maximum set is:

```text
GPIO2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
GPIO12, 13, 14, 15, 16, 17, 18, 19,
GPIO20, 21, 22, 23, 24, 25, 26, 27
```

For the standard special interfaces used in our labs, we should reserve:

```text
I2C1:  GPIO2, GPIO3

SPI0:  GPIO7, GPIO8, GPIO9, GPIO10, GPIO11

UART0: GPIO14, GPIO15
```

The capacitive piTFT additionally uses GPIO24 and GPIO25, while its I2C and SPI signals overlap the pins already reserved above.

Therefore, with I2C, SPI, UART, and the piTFT all in use, the remaining ordinary GPIO set is:

```text
GPIO4, GPIO5, GPIO6,
GPIO12, GPIO13,
GPIO16, GPIO17, GPIO18, GPIO19,
GPIO20, GPIO21, GPIO22, GPIO23,
GPIO26, GPIO27
```

This gives **15 GPIO pins**.

If the four physical piTFT buttons are also installed and reserved, GPIO17, GPIO22, GPIO23, and GPIO27 are no longer available. Then the remaining set becomes:

```text
GPIO4, GPIO5, GPIO6,
GPIO12, GPIO13,
GPIO16, GPIO18, GPIO19,
GPIO20, GPIO21,
GPIO26
```

or **11 GPIO pins**.

Here I am interpreting “special functions” as the principal I2C, SPI, and UART interfaces used in this course. The BCM2711 actually supports many additional alternate pin functions such as PWM, PCM, extra SPI buses, and additional UARTs.

---

### 4. Correct ordering in `start_video`

The correct order is:

```bash
python3 video_control.py &
sudo SDL_VIDEODRIVER=fbcon SDL_FBDEV=/dev/fb1 \
    mplayer -vo sdl -framedrop \
    -input file=/home/pi/video_fifo \
    /home/pi/bigbuckbunny320p.mp4
```

`video_control.py` should be started **first and in the background**. The `&` allows the shell script to continue immediately to the next command.

`mplayer` should then be started **in the foreground**.

This ordering is important because `video_control.py` must be alive to monitor the GPIO buttons, while `mplayer` must be running to read commands from `video_fifo`. The Lab 1 instructions specifically say to start `video_control.py` first and then start `mplayer`.

If `video_control.py` were run in the foreground first, the shell would wait for it to finish and would never reach the `mplayer` command. If `mplayer` were run first in the foreground, the shell would similarly wait for `mplayer`, so `video_control.py` would never start.

When the Quit button is pressed, `video_control.py` writes the `quit` command into the FIFO. `mplayer` receives the command and terminates. Because `mplayer` is the foreground process, the shell script then completes and returns to the `$` command prompt.

---

### 5. How the Raspberry Pi maintains accurate time

The Raspberry Pi 4 does not contain a battery-backed real-time clock. While it is powered on, Linux maintains system time using its normal software clock. When a network connection becomes available, Raspberry Pi OS synchronizes its system clock to a network time source using NTP/network time synchronization. A stock Pi 4 therefore normally gets accurate time shortly after it connects to the network.

A battery-backed external RTC would be useful when the Raspberry Pi must know the correct time immediately after power-up **without having access to the Internet or another NTP server**.

Examples include:

- remote or offline data logging;
- systems that must preserve accurate timestamps after a power failure;
- systems that are disconnected from a network for long periods;
- applications that perform scheduled operations immediately after boot.

In these cases, the RTC continues keeping time while the Raspberry Pi is powered off and can provide the correct time at the next boot.

---

### 6. Why R2 is necessary

R1 is a 10 kΩ pull-up resistor. When the switch is open, it keeps the GPIO input at approximately 3.3 V. When the switch is pressed, the input is pulled to ground.

R2 is a **series protection resistor** between the GPIO pin and the switch/pull-up circuit.

A dangerous software situation occurs if the GPIO pin is accidentally configured as an **output HIGH** instead of an input. If the user then presses the switch, the external circuit connects the other side of R2 to ground.

Without R2, this would create approximately:

```text
GPIO output HIGH → switch → GND
```

which is effectively a short circuit from the GPIO output to ground. A large current could flow through the GPIO output driver and potentially damage the Raspberry Pi.

With R2 = 1 kΩ, the fault current is limited to approximately:

\[
I=\frac{V}{R}=\frac{3.3\text{ V}}{1000\ \Omega}
\approx3.3\text{ mA}
\]

This is much safer for the GPIO.

The 1 kΩ value is a compromise. It is large enough to limit the fault current to only a few milliamps, but small enough that it does not significantly interfere with reading the GPIO as a digital input. In normal input operation, the GPIO input has very high impedance, so almost no current flows through R2.

---

### 7. What happens if `video_fifo` is not created first?

Normally, `video_fifo` should first be created using a command such as:

```bash
mkfifo video_fifo
```

This creates a special FIFO filesystem object. Lab 1 specifically required creation of `video_fifo` before using it to control `mplayer`.

If the FIFO does not exist and `video_control.py` executes something such as:

```python
fifo = open("video_fifo", "w")
```

Python may create an **ordinary regular file** named `video_fifo`, because opening a nonexistent file with mode `"w"` creates a normal file. It does **not** perform the equivalent of `mkfifo`.

Therefore, pressing a button may still cause `video_control.py` to execute normally. For example, it may print:

```text
pause
```

and write:

```text
pause
```

into the regular file.

However, this regular file does not have FIFO behavior. `mplayer` may read the file and reach end-of-file rather than continuously waiting for commands from `video_control.py`. As a result, later button presses will not reliably control the running `mplayer` process.

Therefore:

```text
Does video_control.py respond?    Yes, its Python code can still run.

Does it write data?               Yes, but into a regular file.

Is video_fifo correctly created?  No. It is not a FIFO.

Does mplayer work correctly?      No, continuous IPC is not established.

Is mplayer control reliable?      No.
```

The important point is that the **filesystem name alone does not make an object a FIFO**. It must be created as a FIFO, for example with `mkfifo`. Linux defines a FIFO as a special filesystem object created specifically for named-pipe communication.

---

### 8. Why one button press can produce several hits

One common cause is **mechanical switch bounce**.

A physical pushbutton does not necessarily change electrically from HIGH to LOW exactly once. When its metal contacts first touch, they can physically bounce for a short period:

```text
HIGH ───┐ ┌─┐   ┌────────
        └─┘ └───┘
        one physical press
```

The computer may therefore detect several electrical transitions even though the user pressed the button only once.

This can be reduced using software debouncing, for example:

```python
GPIO.add_event_detect(
    pin,
    GPIO.FALLING,
    callback=my_callback,
    bouncetime=300
)
```

Another possible cause in a polling program is repeatedly checking a button while the user is still holding it down. If the program performs:

```python
if not GPIO.input(pin):
    do_action()
```

many times per second, the same physical press can generate several actions unless a delay or state-change test is added.

Thus, both **switch bounce** and **repeated polling while the button remains pressed** can make one press appear as several hits.

---

### 9. Pygame Surface, Rect, and two-frame animation

A **Surface** is a rectangular collection of pixels. Images, text, and the display itself are represented as Pygame surfaces. For example:

```python
screen = pygame.display.set_mode((320, 240))
ball = pygame.image.load("ball.png")
```

Both `screen` and `ball` are surfaces.

A **Rect** is a rectangular object that stores position and dimensions. It is commonly associated with a Surface and is useful for positioning, movement, boundary checking, and collision detection.

For example:

```python
ball_rect = ball.get_rect()
ball_rect = ball_rect.move(dx, dy)
```

To animate an image, the program repeatedly changes the object's position and redraws the screen. The display is then updated using `pygame.display.flip()` or `pygame.display.update()`.

A two-frame animation can be illustrated as:

```text
FRAME 1
======

1. Clear background
        |
        v
2. Ball position = (x1, y1)
        |
        v
3. Blit ball Surface onto screen Surface
        |
        v
4. pygame.display.flip()
        |
        v
   User sees Frame 1


        update x and y
              |
              v


FRAME 2
======

5. Clear old frame/background
        |
        v
6. Ball position = (x2, y2)
        |
        v
7. Blit ball Surface at new Rect
        |
        v
8. pygame.display.flip()
        |
        v
   User sees Frame 2
```

Repeating this process quickly creates the appearance of continuous motion.

For our Lab 2 bounce program, a `pygame.time.Clock()` was also used to limit the frame rate so that the animation did not run too quickly. The Lab 2 assignment builds the bounce programs by repeatedly updating positions and redrawing the Pygame display.

---

### 10. Two ways to detect touchscreen hits on the piTFT

Pygame provides two useful events for detecting a touchscreen press because piTFT touch events are converted into Pygame mouse events:

```python
MOUSEBUTTONDOWN
MOUSEBUTTONUP
```

The Lab 2 example `sdl_v2.py` checks both events and obtains the touch location with:

```python
x, y = pygame.mouse.get_pos()
```



**Method 1 — MOUSEBUTTONDOWN**

```python
if event.type == pygame.MOUSEBUTTONDOWN:
    x, y = pygame.mouse.get_pos()
```

This detects the moment the user's finger first touches the screen.

**Advantage:** the response is immediate, so it is useful when an action should begin as soon as the user touches a control.

**Method 2 — MOUSEBUTTONUP**

```python
if event.type == pygame.MOUSEBUTTONUP:
    x, y = pygame.mouse.get_pos()
```

This detects the moment the user releases the screen.

**Advantage:** it represents a completed tap and is often convenient for GUI buttons because the program can perform one action after the user finishes the touch. It can also reduce the chance of repeatedly executing an action while the finger remains on the screen.

After detecting either event, the program checks the `(x, y)` coordinates to determine which on-screen button was hit. For example:

```python
if x > 160 and y > 180:
    # Quit button
```

or a Pygame `Rect` can be used:

```python
if quit_rect.collidepoint(x, y):
    # Quit button
```

In our Lab 2 example, `pigame.PiTft().update()` transfers the piTFT touch events into the Pygame event system, allowing them to be processed in the same way as mouse clicks.