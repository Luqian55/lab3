# GitHub: https://github.com/Luqian55/lab3

#client -> channel(9000) -> server(9001)

# first:server then channel then client

from socket import *
import random
import threading

#settings---------------------------------------------------

loss    = 0.0
delay   = 0
reorder = 0.0
dup     = 0.0
seed    = 251006118

listen_port = 9000
server_port = 9001

#------------------------------------------------------------

rng = random.Random(seed)

channelSocket = socket(AF_INET, SOCK_DGRAM)
channelSocket.bind(("", listen_port))

print("Channel started, listening on port", listen_port, "and forwarding to port", server_port)

serverAddr = ("127.0.0.1", server_port)
clientAddr = None
dropped = 0

while True:
    data, addr = channelSocket.recvfrom(65535)

    if clientAddr is None:
        clientAddr = addr
        print("Client connected:", addr)

    if addr == clientAddr:
        destAddr = serverAddr
    else:
        destAddr = clientAddr

    if rng.random() < loss:
        dropped = dropped + 1
        print("Dropped one packet. Total dropped:", dropped)
        continue

    if rng.random() < dup:
        channelSocket.sendto(data, destAddr)

    wait = delay / 1000

    if rng.random() < reorder:
        wait = wait + rng.uniform(0.03, 0.12)

    if wait > 0:
        timer = threading.Timer(
            wait,
            channelSocket.sendto,
            args=(data, destAddr)
        )
        timer.start()
    else:
        channelSocket.sendto(data, destAddr)
