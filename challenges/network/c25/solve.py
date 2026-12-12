#!/usr/bin/env python3
"""
network/c25 live exploration step 3: does the live device actually validate
the incoming CRC field on requests, or does it ignore it?
Connects to scope-approved host network-03.ctfd.contest:30005.
"""
import socket, time

HOST = "network-03.ctfd.contest"
PORT = 30005


def recvall(s, timeout=1.2):
    s.settimeout(timeout)
    chunks = []
    try:
        while True:
            d = s.recv(4096)
            if not d:
                break
            chunks.append(d)
    except socket.timeout:
        pass
    return b"".join(chunks)


def mkframe(typ, sub, addr, data, crc):
    ln = len(data)
    return bytes([0x5a, 0xc3, typ, sub]) + ln.to_bytes(2, "big") + bytes([addr]) + data + crc.to_bytes(2, "big")


def main():
    s = socket.socket()
    s.settimeout(5)
    s.connect((HOST, PORT))
    time.sleep(0.2)
    recvall(s, 0.5)

    tests = [
        ("addr09 sub01 data=0b crc=FFFF (wrong)", mkframe(0x10, 0x01, 0x09, b"\x0b", 0xFFFF)),
        ("addr09 sub01 data=0b crc=0000 (wrong)", mkframe(0x10, 0x01, 0x09, b"\x0b", 0x0000)),
        ("addr00 sub01 data=0b crc=1234 (wrong, but KNOWN-good addr/data combo)", mkframe(0x10, 0x01, 0x00, b"\x0b", 0x1234)),
        ("addr00 sub01 data=0b real crc f33f (control, should always work)", bytes.fromhex("5ac310010001000bf33f")),
    ]

    for name, frame in tests:
        print(f"\n[*] {name}: {frame.hex()}")
        try:
            s.sendall(frame)
        except OSError as e:
            print("send error:", e)
            break
        time.sleep(0.4)
        resp = recvall(s, 1.0)
        print("resp:", resp.hex() if resp else "(none)")

    s.close()


if __name__ == "__main__":
    main()
