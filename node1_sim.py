import socket
import time
import random

HOST = "127.0.0.1"
PORT = 5000

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind((HOST, PORT))
server.listen(1)

print(f" Virtual LoRa node ready at {HOST}:{PORT}. Waiting for gateway connection...")
conn, addr = server.accept()
print(f" Gateway connected from {addr}! Starting packet transmission (Ctrl+C to stop)...")

battery = 4.10
counter = 0

with conn:
    while True:
        counter += 1
        battery = round(max(3.30, battery - 0.01), 2)

        if counter % 3 == 0:
            pax = random.randint(12, 25)
            noise = random.randint(75, 92)
            message = f"AL|PAX:{pax}|DB:{noise}|BAT:{battery}"
        else:
            message = f"HB|BAT:{battery}"

        conn.sendall((message + "\n").encode("utf-8"))
        print(f" Sent to serial stream: {message}")
        time.sleep(5)