while True: 

    command = input("Enter command: ") 

 

    if command == "quit": 

        break 

 

    if command == "pause": 

        with open("video_fifo", "w") as fifo: 

            fifo.write("pause\n") 

    else: 

        print("Invalid command") 

 

print("Program ended.") 
