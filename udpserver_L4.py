import os
import socket
import struct


#define default address

SERVER_IP = "127.0.0.1"
SERVER_PORT = 9001

#type which would decide the data

DATA = 1
ACK = 2
FIN = 3
META = 4
META_ACK = 5

#data handler 1 + 4 + 2 and ack and fin

DATA_HDR = struct.Struct("!BIH")
CONTROL_HDR = struct.Struct("!BI")

#META: type + name length, then filename, then file size + total blocks

META_START = struct.Struct("!BH")
META_END = struct.Struct("!QI")

#create socket with ipv4 and udp

server_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

#bind the ip and port

server_socket.bind((SERVER_IP, SERVER_PORT))

print("UDP L4 server started, listening on", SERVER_PORT)


#send ACK or META_ACK

def send_control(packet_type, value, addr):

    packet = CONTROL_HDR.pack(packet_type, value)

    server_socket.sendto(packet, addr)

    if packet_type == META_ACK:
        print("Sent META_ACK", value, "to", addr)
    else:
        print("Sent ACK", value, "to", addr)


#the next data block that should be received

next_seq = 0

#store out-of-order blocks

pending = {}

#metadata received from client

expected_name = None
expected_size = None
expected_blocks = None

#file opened according to META

file_handle = None

#record FIN information

fin_total = None
finished = False

#record receive information

written_blocks = 0
duplicate_blocks = 0
written_bytes = 0


while True:

    #receive one UDP packet

    packet, client_addr = server_socket.recvfrom(65535)

    if not packet:
        continue

    packet_type = packet[0]

    #receive metadata before file data

    if packet_type == META:

        #META minimum length is 3 + 12 bytes

        if len(packet) < META_START.size + META_END.size:
            print("Ignored META packet: too short")
            continue

        #get type and filename length

        _, name_length = META_START.unpack_from(packet)

        name_data_start = META_START.size
        name_data_end = name_data_start + name_length
        meta_end_start = name_data_end

        #check packet length

        if (
            name_length < 1
            or name_length > 255
            or meta_end_start + META_END.size != len(packet)
        ):
            print("Ignored META packet: invalid name length")
            continue

        #decode filename

        try:
            filename = packet[name_data_start:name_data_end].decode("utf-8")
        except UnicodeDecodeError:
            print("Ignored META packet: filename is not UTF-8")
            continue

        #get file size and total blocks

        total_size, total_blocks = META_END.unpack_from(
            packet,
            meta_end_start
        )

        #check total blocks

        correct_blocks = (total_size + 1023) // 1024

        if total_blocks != correct_blocks:
            print("Ignored META packet: total blocks mismatch")
            continue

        #do not allow paths in filename

        if (
            filename in (".", "..")
            or "/" in filename
            or "\\" in filename
            or ":" in filename
            or os.path.basename(filename) != filename
        ):
            print("Ignored META packet: unsafe filename")
            continue

        current_metadata = (
            filename,
            total_size,
            total_blocks
        )

        #open output file only after valid META

        if file_handle is None:
            expected_name = filename
            expected_size = total_size
            expected_blocks = total_blocks

            file_handle = open(expected_name, "wb")

            print(
                "Received META:",
                "name=", expected_name,
                "size=", expected_size,
                "blocks=", expected_blocks
            )

        #repeated META must describe the same file

        elif (
            expected_name,
            expected_size,
            expected_blocks
        ) != current_metadata:
            print("Ignored META packet: metadata changed")
            continue

        #send META_ACK even if META was repeated

        send_control(META_ACK, expected_blocks, client_addr)
        continue

    #DATA and FIN must come after META

    if file_handle is None:
        print("Ignored packet before META")
        continue

    #receive data packet

    if packet_type == DATA:

        if len(packet) < DATA_HDR.size:
            print("Ignored DATA packet: header too short")
            continue

        #get type, block number and data length

        _, seq, data_len = DATA_HDR.unpack_from(packet)

        payload = packet[DATA_HDR.size:]

        #check data length

        if data_len < 1 or data_len > 1024 or len(payload) != data_len:
            print("Ignored DATA packet: invalid length")
            continue

        #if finished already

        if finished:
            duplicate_blocks += 1
            print("Duplicate block", seq, "ignored after FIN")
            send_control(ACK, expected_blocks + 1, client_addr)
            continue

        #duplicate block

        if seq < next_seq:
            duplicate_blocks += 1
            print("Duplicate block", seq, "ignored")
            send_control(ACK, next_seq, client_addr)
            continue

        #duplicate buffered block

        if seq in pending:
            duplicate_blocks += 1
            print("Duplicate buffered block", seq, "ignored")
            send_control(ACK, next_seq, client_addr)
            continue

        #store block

        pending[seq] = payload

        if seq > next_seq:
            print("Buffered out-of-order block", seq)

        #write continuous blocks

        while next_seq in pending:

            data = pending.pop(next_seq)

            file_handle.write(data)

            #flush so output file is visible

            file_handle.flush()

            written_blocks += 1
            written_bytes += len(data)

            print(
                "Wrote block",
                next_seq,
                "bytes:",
                len(data)
            )

            next_seq += 1

        #finish if FIN was received early

        if (
            fin_total is not None
            and not finished
            and next_seq == fin_total
            and written_bytes == expected_size
        ):
            finished = True
            print(
                "All blocks received:",
                written_blocks,
                "blocks,",
                written_bytes,
                "bytes"
            )

        #send next expected block ACK

        if finished:
            ack_next = expected_blocks + 1
        else:
            ack_next = next_seq

        send_control(ACK, ack_next, client_addr)

    #receive FIN

    elif packet_type == FIN:

        if len(packet) < CONTROL_HDR.size:
            print("Ignored FIN packet: header too short")
            continue

        #get total blocks from FIN

        _, total_blocks = CONTROL_HDR.unpack_from(packet)

        #FIN must match META

        if total_blocks != expected_blocks:
            print("Ignored FIN: total blocks mismatch")
            continue

        #first FIN

        if fin_total is None:

            fin_total = total_blocks

            print("Received FIN, total blocks:", fin_total)

            #all blocks and bytes must match metadata

            if (
                next_seq == expected_blocks
                and written_bytes == expected_size
            ):
                finished = True
                print(
                    "FIN confirmed:",
                    written_blocks,
                    "blocks,",
                    written_bytes,
                    "bytes"
                )

        #send ACK for first or repeated FIN

        if finished:
            ack_next = expected_blocks + 1
        else:
            ack_next = next_seq

        send_control(ACK, ack_next, client_addr)

    else:
        print("Ignored unknown packet type:", packet_type)

    #print receive stats

    print(
        "Stats:",
        "written=", written_blocks,
        "duplicates=", duplicate_blocks,
        "bytes=", written_bytes
    )
