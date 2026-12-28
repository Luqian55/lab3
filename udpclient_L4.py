import os
import socket
import struct
import time


#define channel address

CHANNEL_IP = "127.0.0.1"
CHANNEL_PORT = 9000

#file used as L4 input

INPUT_FILE = "L4_input.zip"

#filename negotiated with server

OUTPUT_NAME = "L4_received.zip"

#block size

CHUNK_SIZE = 1024

#ACK timeout

TIMEOUT = 2.0

#packet types

DATA = 1
ACK = 2
FIN = 3
META = 4
META_ACK = 5

#packet formats

DATA_HDR = struct.Struct("!BIH")
CONTROL_HDR = struct.Struct("!BI")

#META: type + name length

META_START = struct.Struct("!BH")

#file size + total blocks

META_END = struct.Struct("!QI")

#create UDP socket

client_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

print("Sending L4 file:", INPUT_FILE)
print("Target filename:", OUTPUT_NAME)
print("Target:", CHANNEL_IP, CHANNEL_PORT)

#record ACK information

ack_packets_received = 0
data_acks_received = 0
meta_ack_received = False
final_ack_received = False

#record retransmission information

retransmission_attempts = 0
retransmitted_data_blocks = set()
fin_retransmissions = 0
meta_retransmissions = 0


#send META and wait for META_ACK

def send_meta_and_wait_ack(packet, total_blocks):

    global meta_ack_received
    global meta_retransmissions

    #send META first

    client_socket.sendto(packet, (CHANNEL_IP, CHANNEL_PORT))

    while True:

        deadline = time.monotonic() + TIMEOUT
        confirmed = False

        #wait META_ACK before timeout

        while True:

            remaining = deadline - time.monotonic()

            if remaining <= 0:
                break

            client_socket.settimeout(remaining)

            try:
                reply, _ = client_socket.recvfrom(65535)
            except socket.timeout:
                break

            if len(reply) < CONTROL_HDR.size:
                continue

            reply_type, reply_blocks = CONTROL_HDR.unpack_from(reply)

            #check META_ACK and total blocks

            if (
                reply_type == META_ACK
                and reply_blocks == total_blocks
            ):
                meta_ack_received = True
                print("Received META_ACK", reply_blocks)
                confirmed = True
                break

        if confirmed:
            return

        #META not confirmed

        meta_retransmissions += 1
        print("Timeout: retransmitting META")

        client_socket.sendto(packet, (CHANNEL_IP, CHANNEL_PORT))


#send DATA or FIN and wait for ACK

def send_and_wait_ack(packet, seq, is_final=False):

    global ack_packets_received
    global data_acks_received
    global final_ack_received
    global retransmission_attempts
    global fin_retransmissions

    #send packet

    client_socket.sendto(packet, (CHANNEL_IP, CHANNEL_PORT))

    while True:

        deadline = time.monotonic() + TIMEOUT
        confirmed = False

        while True:

            remaining = deadline - time.monotonic()

            if remaining <= 0:
                break

            client_socket.settimeout(remaining)

            try:
                reply, _ = client_socket.recvfrom(65535)
            except socket.timeout:
                break

            if len(reply) < CONTROL_HDR.size:
                continue

            reply_type, ack_next = CONTROL_HDR.unpack_from(reply)

            #META_ACK cannot confirm a DATA packet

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

            #old ACK

            ack_packets_received += 1
            print("Ignored old ACK", ack_next)

        if confirmed:
            return

        #no useful ACK

        retransmission_attempts += 1

        if is_final:
            fin_retransmissions += 1
            print("Timeout: retransmitting FIN", seq)
        else:
            retransmitted_data_blocks.add(seq)
            print("Timeout: retransmitting block", seq)

        client_socket.sendto(packet, (CHANNEL_IP, CHANNEL_PORT))


#get input file size

file_size = os.path.getsize(INPUT_FILE)

#calculate total blocks

total_blocks = (file_size + 1023) // 1024

#encode target filename

name_bytes = OUTPUT_NAME.encode("utf-8")

#check filename length

if len(name_bytes) < 1 or len(name_bytes) > 255:
    raise ValueError("Output filename must be 1 to 255 bytes")

#build META packet

meta_packet = (
    META_START.pack(META, len(name_bytes))
    + name_bytes
    + META_END.pack(file_size, total_blocks)
)

#record start time

start_time = time.perf_counter()

print(
    "Sending META:",
    "name=", OUTPUT_NAME,
    "size=", file_size,
    "blocks=", total_blocks
)

#send META and wait for META_ACK

send_meta_and_wait_ack(
    meta_packet,
    total_blocks
)

#number of sent data blocks

block_count = 0

#number of sent data bytes

total_bytes = 0

#open file in binary read mode

with open(INPUT_FILE, "rb") as file:

    while True:

        #read at most 1024 bytes

        chunk = file.read(CHUNK_SIZE)

        if not chunk:
            break

        seq = block_count

        #make DATA packet

        packet = DATA_HDR.pack(
            DATA,
            seq,
            len(chunk)
        ) + chunk

        print(
            "Sending block",
            seq,
            "bytes:",
            len(chunk)
        )

        #wait for block ACK

        send_and_wait_ack(
            packet,
            seq,
            False
        )

        block_count += 1
        total_bytes += len(chunk)

#make FIN packet

fin_packet = CONTROL_HDR.pack(FIN, block_count)

print("Sending FIN, total blocks:", block_count)

#wait for FIN ACK

send_and_wait_ack(
    fin_packet,
    block_count,
    True
)

#total time

elapsed = time.perf_counter() - start_time

client_socket.close()

print("L4 file sent successfully.")
print("Negotiated filename:", OUTPUT_NAME)
print("Data blocks:", block_count)
print("Total bytes:", total_bytes)
print("META ACK received:", meta_ack_received)
print("Data ACKs:", data_acks_received)
print("ACK packets received:", ack_packets_received)
print("Final ACK received:", final_ack_received)
print("Retransmitted data blocks:", len(retransmitted_data_blocks))
print("Retransmission attempts:", retransmission_attempts)
print("META retransmissions:", meta_retransmissions)
print("FIN retransmissions:", fin_retransmissions)
print("Elapsed time:", round(elapsed, 3), "seconds")
