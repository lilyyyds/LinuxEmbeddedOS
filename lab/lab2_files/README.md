# ECE5725 Lab 2 中文准备包（Week 1 + Week 2）

**从 `Lab2_中文操作指南.pdf` 开始读。** PDF 在压缩包外另提供，下面是代码使用说明。这里是根据老师的 Lab 2 指导书写出的**独立参考实现**，不是对你上次 Lab 1 源码逐行修改的最终版。树莓派、显示设备、外接电路、`mplayer` 输出参数、触摸屏驱动没有在这台环境里实机验证。

## 先说最重要的 4 件事

1. **接线前关电源，接好后请 TA 检查再上电。** 两个外接按钮用 GPIO26 和 GPIO16 仅为候选。GPIO16 是否空闲需看你自己的 piTFT/其他连线。请不要照着文件直接接电。
2. piTFT 原有按钮 GPIO17/22/23/27 的功能映射采用参考设定，与你上一次 Lab 1 的代码不同时，以**你上次实际跑通的映射**为准，统一改 `week1/button_config.py`。
3. Week 1 的两个视频启动脚本中，**可能需加入上次已跑通的 MPlayer piTFT 输出参数**；这里不知道你设备上的完整命令，不能替你假设显示配置。
4. Week 2 的 `pigame.py`、`pitft_touchscreen.py`、学校的 `sdl_v2.py` 必须按课程指导下载，**不包含在本准备包中**。桌面模拟运行我们的动画和菜单不需要它们。

## 文件列表 / file inventory

```
week1/
  button_config.py                  BCM pins, label and MPlayer command
  six_buttons.py                    test 6 physical buttons
  video_common.py                   FIFO writer
  more_video_control.py             video control: polling
  more_video_control_cb.py          video control: edge-event callbacks
  start_video[.sh]                  MPlayer + polling launcher
  start_video_cb[.sh]               MPlayer + callback launcher
  calibrate_v1.py                   baseline perf
  more_video_control_perf.py        fixed-time poll/perf (no video)
  more_video_control_cb_perf.py     fixed-time callback/perf (no video)
week2/
  ball_core.py                      physics engine shared by animations/menus
  app_support.py                    pygame + optional touch/physical bail-out
  bounce.py                         1 ball
  two_bounce.py                     2 balls overlap transparently
  two_collide.py                    2 balls collide
  quit_button.py                    1 touch quit button
  screen_coordinates.py            coordinates + CSV log
  two_button.py                     level-1 start/quit, animation
  control_two_collide.py            level-1 and level-2 touch menu
  [ADD] pigame.py, pitft_touchscreen.py  from course-linked GitHub repos
  [ADD] sdl_v2.py                    from class server for initial touch check
```

## Week 1 使用

```bash
cd ~/Lab2/week1
python3 six_buttons.py                      # TA 检查接线之后
./start_video /你的/视频文件.mp4            # 适配上次 Lab1 MPlayer 参数
./start_video_cb /你的/视频文件.mp4
sudo apt-get install linux-perf            # 按课程指导检查后安装
perf --version
perf stat python3 calibrate_v1.py
POLL_INTERVAL=0.2 perf stat python3 more_video_control_perf.py
perf stat python3 more_video_control_cb_perf.py
# 对不同循环延迟再分别跑：0.02 0.002 0.0002 0.00002 0
```

perf 代码为了比较按钮检测开销，**不播放视频，也不执行按下按钮的功能**。同样的十秒、同样的屏幕配置、测试过程中都不按按钮，避免结果被播放视频及人工按键动作污染。microsecond 级 `sleep` 并不保证 Linux 精确睡眠。

## Week 2 使用

```bash
cd ~/Lab2/week2
python3 bounce.py                 # 桌面窗口调试
python3 two_bounce.py
python3 two_collide.py
python3 quit_button.py
python3 screen_coordinates.py --log ../data/touch_log.csv
python3 two_button.py
python3 control_two_collide.py

# 在 piTFT 驱动完成配置、进入 piTFT 本机命令行、文件依赖已复制之后：
sudo python3 two_collide.py --physical-bail   # Week 1 piTFT，触摸驱动尚未配置时
sudo python3 screen_coordinates.py --touch --log ../data/touch_log.csv
sudo python3 control_two_collide.py --touch
```

如学校的设备配置需要旧 framebuffer 方式，先请 TA 确认，再尝试 `--legacy-fbcon`。不要在已配置 DRM 的环境中无差别复制旧 `fbcon` 设置。`--touch` 将启用 GPIO27 实体退出按钮和 pigame；桌面上不加 `--touch`，用鼠标模拟触摸，Esc 退出。

## 报告和验收

Week 1：截图/记录 6 个按钮、poll 和 callback 视频控制、两个启动脚本、6 种轮询间隔和 callback 的 perf 结果、3 个动画，解释忙轮询的 CPU 开销。Week 2：演示触摸检查、Quit、坐标、Start/Quit、二级菜单和实体退出；保存覆盖整个屏幕的 20 次触摸坐标（CSV）。每次完成后备份文件和 SD 卡。

**注意：这个代码包是一个供你理解、修改和当场调试的起点，并不表示已在课程实机上通过测试或符合你们 TA 的最终验收要求。**
