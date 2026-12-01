#
# jfs9 9/12/2023  example to illustrate python dictionaries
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
#
#               Key  :  Value
#                V       V
dictionary1 = { 'Bob':'rwm99', 'Jacob':'jem43', 'Fred':'fes22' }

if user_num == 1:
    print ("entire dictionary = " + str( dictionary1 ) )
    print ("element of dictionary = " + dictionary1[ 'Bob' ])
    print ("")
    print ("list name and netid (keys and values) for entire dictionary")
    for (name, netid) in dictionary1.items():
        print(name + " " + netid)
    print ("")
    print ("Remove item from dictionary")
    dictionary1.pop('Fred')
    print ("entire dictionary = " + str( dictionary1 ) )
    print ("")
    print ("Add item to dictionary" )
    dictionary1['Fred'] = 'fes22'
    print ("entire dictionary = " + str( dictionary1 ) )
    
else:
    print ("Enter only a 1")




