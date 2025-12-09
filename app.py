import agent
while True:
    user = input("you: ")
    if user in ["quit", "exit"]:
        break
    #response = agent.handle(user)  # decides tool vs memory vs reply
    #print("coach:", response)
 