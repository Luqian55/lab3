# GitHub: https://github.com/Luqian55/lab3

import socket

#create UDP Socket

#creat a ipv4 and udp socket to s

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

#make this process-s to ip 127.0.0.1 and socket 9001

s.bind(("127.0.0.1",9001))

#make reader kown this service is starting

print("echo server started, listening on 9001")

#make a deaom to receive

while True:

    #use date and addr to record the sender's info and address
    
    data , addr = s.recvfrom(65535)

    #print date and address to check

    print("echo received:", data, "from", addr)

    #sent back to sender

    s.sendto(data,addr)
