# GitHub: https://github.com/Luqian55/lab3

import socket
import time

#Define some default ip and port

CHANNEL_IP = "127.0.0.1"
CHANNEL_PORT = 9000

#FILE which should be send

INPUT_FILE = "test.txt"

#the most big size

CHUNK_SIZE = 1024

#creat a udp

client_socket = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)

print("Sending file:", INPUT_FILE)
print("Target:", CHANNEL_IP, CHANNEL_PORT)

#open file only read mod

with open(INPUT_FILE,"rb") as file:

    #define the blocks and Bytes which has already sent

    block_count = 0

    total_bytes = 0

    #always read from the file

    while True:

        #read max size once

        chunk = file.read(CHUNK_SIZE)

        #finish significance

        if not chunk:
            break
        
        #sent out to destination

        bytes_sent = client_socket.sendto(chunk,(CHANNEL_IP,CHANNEL_PORT))

        #record

        block_count = block_count + 1
        total_bytes = total_bytes + bytes_sent

        print(
            "Sent block",
            block_count,
            "size:",
            bytes_sent
        )        

        #don't sent to much
        
        time.sleep(0.002)

print("File sent.")
print("Total blocks:", block_count)
print("Total bytes:", total_bytes)
