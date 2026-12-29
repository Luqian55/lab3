# GitHub: https://github.com/Luqian55/lab3

import socket
import struct

#define default something

SERVER_IP   = "127.0.0.1"
SERVER_PORT = 9001 

# OUT data to this file

OUT_FILE = "received.png"

#type which would decide the data

DATA = 1
ACK = 2
FIN = 3

#data handler 1 + 4 + 2 and ack and fin

DATA_HDR = struct.Struct("!BIH")
CONTROL_HDR = struct.Struct("!BI")

#create a socket named server_socket with ipv4 and udp

server_socket = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)

# bind the ip and port

server_socket.bind((SERVER_IP, SERVER_PORT))

print("UDP server started, listening on", SERVER_PORT)

#send fuction

def send_ack(addr,ack_next):

    #creat a ack bag

    packet = CONTROL_HDR.pack(ACK,ack_next)

    server_socket.sendto(packet,addr)

    print("Sent ACK", ack_next, "to", addr)

#the hope next seq

next_seq = 0

#make some protect to the data come early

pending = {}

#record fin's count

fin_total = None

#make a flag to konw whether finished

finished = False

#record others infomation

written_blocks = 0

duplicate_blocks = 0

written_bytes = 0

with open(OUT_FILE,"wb") as file:

    #constantly to receive data

    while True:

        packet,client_addr = server_socket.recvfrom(65535)

        if not packet:

            continue

        packet_type = packet[0]

        #transform the data using the type

        if packet_type == DATA:
            if len(packet) < DATA_HDR.size:
                print("Ignored DATA packet: header too short")
                continue

            _, seq, data_len = DATA_HDR.unpack_from(packet)

            payload = packet[DATA_HDR.size:]

            #using the size ruler to limit the lens

            if data_len < 1 or data_len > 1024 or len(payload) != data_len:
                print("Ignored DATA packet: invalid length")
                continue

            #after fin ,receive data again

            if finished:
                duplicate_blocks += 1
                print("Duplicate block", seq, "ignored after FIN")
                send_ack(client_addr, fin_total + 1)
                continue

            #if seq < next_seq
            if seq < next_seq:
                duplicate_blocks += 1
                print("Duplicate block", seq, "ignored")
                send_ack(client_addr, next_seq)
                continue

            #if has received the data blocks

            if seq in pending:
                duplicate_blocks += 1
                print("Duplicate buffered block", seq, "ignored")
                send_ack(client_addr, next_seq)
                continue

            pending[seq] = payload

            #if the data between received and the need

            if seq > next_seq:

                print("Buffered out-of-order block", seq)

            #if the need seq coming and solve the gotten packet received

            while next_seq in pending:
                data = pending.pop(next_seq)

                file.write(data)

                #again
                
                file.flush()

                written_blocks += 1
                written_bytes += len(data)

                print(
                    "Wrote block",
                    next_seq,
                    "bytes:",
                    len(data)
                )

                next_seq += 1

            #if fin come to early

            if(
                fin_total is not None
                and not finished
                and next_seq == fin_total
            ):
                finished = True

                #okok finished

                print(
                    "All blocks received:",
                    written_blocks,
                    "blocks,",
                    written_bytes,
                    "bytes"
                )

            #according ruler to send ack

            if finished:
                ack_next = fin_total + 1
            else:
                ack_next = next_seq

            send_ack(client_addr, ack_next)

        #make the fin outpacket and finished all

        elif packet_type == FIN:

            #IF len is not 5 enough

            if len(packet) < CONTROL_HDR.size:
                print("Ignored FIN packet: header too short")
                continue

            #konw the data in fin

            _,total_blocks = CONTROL_HDR.unpack_from(packet)

            #get the all blocks count and record

            if fin_total is None:
                fin_total = total_blocks
                print("Received FIN, total blocks:", fin_total)

                #if the data is ready

                if next_seq == fin_total:
                    finished = True
                    print(
                        "FIN confirmed:",
                        written_blocks,
                        "blocks,",
                        written_bytes,
                        "bytes"
                    )

            #the total blocks and the fin's must be the same

            elif fin_total != total_blocks:
                print("Ignored FIN with different total blocks")
                continue

            #send ACK for first or repeated FIN

            if finished:
                ack_next = fin_total + 1
            else:
                ack_next = next_seq

            send_ack(client_addr, ack_next)

        else:
            print("Ignored unknown packet type:", packet_type)

        print(
            "Stats:",
            "written=", written_blocks,
            "duplicates=", duplicate_blocks,
            "bytes=", written_bytes
        )
