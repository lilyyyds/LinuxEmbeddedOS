#
# jfs9 9/12/2023  example to illustrate python functions 
#

# function to check that an input value is a number
def check_for_number():
    prompt_text = "Enter a number: "
    is_number = False
    while not is_number:
        is_number = True
        try:
            user_num = int( input (prompt_text) )
#        except SyntaxError:
#        except ValueError:
        except (NameError, ValueError, SyntaxError):
            print ("That is not a number.  Please enter a number")
            is_number = False
    return user_num

# main program begins below

user_num = check_for_number()  # Call function to check for a number as input

# Setup Python dictionary
dictionary1 = { 'Bob':'rwm99', 'Jacob':'jem43', 'Fred':'fes22' }

if user_num == 1:
    print ("entire dictionary1 = " + str( dictionary1 ) )
  #  print ("entire dictionary1 = " +  dictionary1) 
    print ("element of dictionary = " + dictionary1[ 'Bob' ] )
    print ( "" )
    print ( "list name and netid (keys and values) for entire dictionary" )
    for (name, netid) in dictionary1.items():
        print(name + " " + netid)
    print ("")
    print ("Remove item form dictionary")
    dictionary1.pop('Fred')
    print ("entire dictionary1 = " + str( dictionary1 ))
    print ("")
    print ("Add item to dictionary")
    dictionary1['Fred'] = 'fes22'
    print ("entire dictionary1 = " + str( dictionary1 ))
    
else:
    print ("Enter only a 1")




