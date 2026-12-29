# GitHub: https://github.com/Luqian55/lab3

import os
import socket
import struct
import time

#define channel address

CHANNEL_IP = "127.0.0.1"
CHANNEL_PORT = 9000

#file used as this time's input

OUTPUT_NAME = "L4_received.zip"
INPUT_FILE = "L4_input.zip"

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

#THESE type has defined in others files so i don't want to write again

DATA_HDR = struct.Struct("!BIH")

CONTROL_HDR = struct.Struct("!BI")

META_START = struct.Struct("!BH")

META_END = struct.Struct("!QI")

#create UDP socket

client_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

print("Sending L4 file:", INPUT_FILE)
print("Target filename:", OUTPUT_NAME)
print("Target:", CHANNEL_IP, CHANNEL_PORT)

#record ACK information including alldata data and META and METAACK and finack

ack_packets_received = 0
data_acks_received = 0
meta_ack_received = False
final_ack_received = False

#record retransmission information which could show the situation in inet

#includes dataorfin and allretanslationdatablocks and finretanslation and METAR

retransmission_attempts = 0
retransmitted_data_blocks = set()
fin_retransmissions = 0
meta_retransmissions = 0

#use this to Send META and wait for META_ACK

def send_meta_and_wait_ack(packet, total_blocks):
    #infomation in META
    global meta_ack_received
    global meta_retransmissions

    # Send the META packet for the first time.
    client_socket.sendto(packet, (CHANNEL_IP, CHANNEL_PORT))

    while True:

        #timer which is important

        deadline = time.monotonic() + TIMEOUT

        # Indicates whether a valid META_ACK has arrived.

        confirmed = False

        # Keep receiving until the deadline.

        while True:

            # Seconds left before timeout

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            client_socket.settimeout(remaining)

            try:
                 # reply
                 reply, _ = client_socket.recvfrom(65535)

            except:
                break

            # A control packet is 5 bytes: 1-byte type + 4-byte value.

            if len(reply) < CONTROL_HDR.size:
                continue

            reply_type, reply_blocks = CONTROL_HDR.unpack_from(reply)

            # Check type this is META_ACK and that total blocks right

            if (
                reply_type == META_ACK
                and reply_blocks == total_blocks
            ):
                meta_ack_received = True
                print("Received META_ACK", reply_blocks)
                confirmed = True
                break

        #swith send type to data follow the rule of METAsizebloacks

        if confirmed:
            return

        #if not is errorimformation

        meta_retransmissions += 1
        print("Timeout: retransmitting META")

        #Send the same META again

        client_socket.sendto(packet, (CHANNEL_IP, CHANNEL_PORT))

#------------------------------------------------------------------------
#------------------------------------------------------------------------
#------------------------------------------------------------------------
#------------------------------------------------------------------------

#form here is all like L2 and L3 so i didn't writte it again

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

#----------------------------------------------------------
#----------------------------------------------------------
#this part is l4 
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

#--------------------------------------------
#--------------------------------------------
#from here again too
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













































