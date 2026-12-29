# GitHub: https://github.com/Luqian55/lab3

import socket
import struct
import time

#define the channel address

CHANNEL_IP = "127.0.0.1"
CHANNEL_PORT = 9000

#file which should be sent

INPUT_FILE = "test.txt"

#max bytes in one block

CHUNK_SIZE = 1024

#wait this many seconds for ACK

TIMEOUT = 2.0

#type which would decide the data

DATA = 1
ACK = 2
FIN = 3

#data handler 1 + 4 + 2 and ack and fin

DATA_HDR = struct.Struct("!BIH")
CONTROL_HDR = struct.Struct("!BI")

#create a socket for UDP

client_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

print("Sending file:", INPUT_FILE)
print("Target:", CHANNEL_IP, CHANNEL_PORT)

#record ACK information

ack_packets_received = 0
data_acks_received = 0
final_ack_received = False

#record retransmission information

retransmission_attempts = 0
retransmitted_data_blocks = set()
fin_retransmissions = 0

#send one packet and wait for its ACK

def send_and_wait_ack(packet, seq, is_final=False):
    global ack_packets_received
    global data_acks_received
    global final_ack_received
    global retransmission_attempts
    global fin_retransmissions

    #send the packet first

    client_socket.sendto(packet, (CHANNEL_IP, CHANNEL_PORT))

    while True:

        #record the time limit for this wait

        deadline = time.monotonic() + TIMEOUT

        #whether this packet has been confirmed

        confirmed = False

        #keep checking packets before timeout

        while True:
            remaining = deadline - time.monotonic()

            if remaining <= 0:
                break

            #only wait for the remaining time

            client_socket.settimeout(remaining)

            try:
                reply, _ = client_socket.recvfrom(65535)
            except socket.timeout:
                break

            #a control header is 5 bytes

            if len(reply) < CONTROL_HDR.size:
                continue

            reply_type, ack_next = CONTROL_HDR.unpack_from(reply)

            #ignore packets which are not ACK

            if reply_type != ACK:
                continue

            #ack_next > seq means this and earlier blocks are confirmed

            if ack_next > seq:
                ack_packets_received += 1

                if is_final:
                    final_ack_received = True
                    print("Received final ACK", ack_next)
                else:
                    data_acks_received += 1
                    print("Received ACK", ack_next, "for block", seq)

                confirmed = True
                break

            #an old ACK cannot confirm the current packet

            ack_packets_received += 1
            print("Ignored old ACK", ack_next)

        #stop waiting after confirmation

        if confirmed:
            return

        #no useful ACK came before timeout

        retransmission_attempts += 1

        if is_final:
            fin_retransmissions += 1
            print("Timeout: retransmitting FIN", seq)
        else:
            retransmitted_data_blocks.add(seq)
            print("Timeout: retransmitting block", seq)

        #send the same packet again

        client_socket.sendto(packet, (CHANNEL_IP, CHANNEL_PORT))

#record start time

start_time = time.perf_counter()

#number of sent data blocks

block_count = 0

#number of sent data bytes

total_bytes = 0

#open file in binary read mode

with open(INPUT_FILE, "rb") as file:
    while True:

        #read at most 1024 bytes

        chunk = file.read(CHUNK_SIZE)

        #empty means the file is finished

        if not chunk:
            break

        #current block number

        seq = block_count

        #make a DATA bag

        packet = DATA_HDR.pack(DATA, seq, len(chunk)) + chunk

        print("Sending block", seq, "bytes:", len(chunk))

        #send block and wait for ACK

        send_and_wait_ack(packet, seq, False)

        block_count += 1
        total_bytes += len(chunk)

#make a FIN bag with total blocks

fin_packet = CONTROL_HDR.pack(FIN, block_count)

print("Sending FIN, total blocks:", block_count)

#wait for FIN ACK too

send_and_wait_ack(fin_packet, block_count, True)

#calculate total time

elapsed = time.perf_counter() - start_time

client_socket.close()

print("File sent successfully.")
print("Data blocks:", block_count)
print("Total bytes:", total_bytes)
print("Data ACKs:", data_acks_received)
print("ACK packets received:", ack_packets_received)
print("Final ACK received:", final_ack_received)
print("Retransmitted data blocks:", len(retransmitted_data_blocks))
print("Retransmission attempts:", retransmission_attempts)
print("FIN retransmissions:", fin_retransmissions)
print("Elapsed time:", round(elapsed, 3), "seconds")
