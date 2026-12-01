#
# jfs9 9/10/2026: modifications for string based input commands 
#
#                 input test
#
prompt_text = "Enter a text command: "
my_command = "start"
while (my_command!="quit"):
   my_command = str( input (prompt_text) )
   print ( "Entered text = " + my_command )
