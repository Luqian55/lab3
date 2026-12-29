# GitHub: https://github.com/Luqian55/lab3

import socket
import sys

#sys.argv[1] is "9001",then make it to 9001 and there is a default cheack 9001

port = int(sys.argv[1]) if len(sys.argv) > 1 else 9001

#creat udp socket ipv4 and udp to c

c = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)

#set timer is 2s

c.settimeout(2)

#sent a udp ,using B data to dstip and dstsocket

c.sendto(b"hello",("127.0.0.1",port))

#waiting

try:
    
    #receive info

    data, addr = c.recvfrom(65535)

    #using print to show it

    print("got:",data)

    print("from:",addr)

except socket.timeout:

    print("timeout: did not receive a reply")  
