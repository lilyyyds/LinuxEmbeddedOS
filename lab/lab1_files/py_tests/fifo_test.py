fifo = open("/home/pi/lab1_files/video_fifo", "w")

while True:
    cmd = input("> ").strip()

    if cmd == "q":
        break
    elif cmd == "p":
        fifo.write("pause\n")
        fifo.flush()
fifo.close()

