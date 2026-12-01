#
# jfs9 9/12/2023  example to illustrate python lists
#

prompt_text = "Enter a number: "

is_number = False

while not is_number:
    is_number = True
    try:
        user_num = int( input (prompt_text) )
    ## except ValueError:
    except (NameError, ValueError, SyntaxError):
        print ("That is not a number.  Please enter a number")
        is_number = False

# List of elements
list1 = ["This", "is", "a", "List", 99]

# List of lists
list2 = [ ["This", "is", "part1"], ["This", "is", "part2"] ]

if user_num == 1:
    print ("first element of list1 = " + list1[0] )
    print ("entire list1 = " + str( list1 ) )

    print ("enumerated list1 values: ")
    for (i, x) in enumerate(list1):
        print(i, x)
    print ("")

    print ("add an item to list1:" )
    list1.append ("new item")
    print ("   new list1 = " + str (list1) )

    print ("remove a list new item:" )
    list1.pop ()
    print ("   restored list1 = " + str (list1) )
    
elif user_num == 2:
    print ("entire list2 = " + str( list2) )
    print('')
    print ("first element of list2 = " + list2[0][0] )

    for (i, x) in enumerate(list2):
        print ('')
        print(i, x)
        for (j, y) in enumerate(x):
            print (j, y)
else:
    print ("Enter either 1 or 2")




