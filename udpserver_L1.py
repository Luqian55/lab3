# GitHub: https://github.com/Luqian55/lab3

import socket

# Define some allvalue

SERVER_IP   = "127.0.0.1"
SERVER_PORT = 9001

#received data put into this

OUT_FILE = "received.txt"

#create a udp socket which use ipv4 and udp to server_socket

server_socket = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)

#Define this socket's ip and port

server_socket.bind((SERVER_IP,SERVER_PORT))

print("UDP server started, listening on", SERVER_PORT)

#Ready to write outfile

with open(OUT_FILE,"wb") as file:
    while True:
        
        #waiting for a new UDP coming

        data,client_addr = server_socket.recvfrom(65535)

        #write now

        file.write(data)
        # Flush the Python write buffer so received.txt reflects each block
        # even while the server is still running.
        file.flush()

        print(
            "Received",
            len(data),
            "bytes from",
            client_addr
        )
