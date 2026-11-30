import sqlite3
import threading
import time
from datetime import datetime
import serial

SERIAL_PORT = "socket://127.0.0.1:5000"  # Replace with actual COM port when hardware arrives (e.g., "COM5")
BAUD_RATE = 115200
WATCHDOG_LIMIT_SECONDS = 7200  # 2 hours = 7200 seconds

conn = sqlite3.connect("meshpoint_logs.db", check_same_thread=False)
db_lock = threading.Lock()
cursor = conn.cursor()
cursor.execute("""
    CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT,
        msg_type TEXT,
        pax INTEGER,
        noise_db INTEGER,
        battery REAL,
        raw_message TEXT
    )
""")
conn.commit()

last_seen = time.time()
offline_logged = False

def parse_and_save(message):
    global last_seen, offline_logged
    message = message.strip()
    if not message:
        return

    parts = message.split("|")
    msg_type = parts[0]
    if msg_type not in ("HB", "AL"):
        print(f" Ignored debug output: {message}")
        return

    data = {"PAX": None, "DB": None, "BAT": None}
    for part in parts[1:]:
        if ":" in part:
            key, value = part.split(":", 1)
            data[key] = value

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with db_lock:
        cursor.execute(
            "INSERT INTO logs (timestamp, msg_type, pax, noise_db, battery, raw_message) VALUES (?, ?, ?, ?, ?, ?)",
            (timestamp, msg_type, data["PAX"], data["DB"], data["BAT"], message)
        )
        conn.commit()

    last_seen = time.time()
    offline_logged = False

    if msg_type == "AL":
        print(f" [{timestamp}] ALARM logged -> PAX: {data['PAX']} | Noise: {data['DB']} dB | Bat: {data['BAT']}V")
    else:
        print(f" [{timestamp}] HEARTBEAT logged -> Bat: {data['BAT']}V")

def watchdog_loop():
    global offline_logged
    while True:
        time.sleep(10)
        elapsed = time.time() - last_seen
        if elapsed > WATCHDOG_LIMIT_SECONDS and not offline_logged:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with db_lock:
                cursor.execute(
                    "INSERT INTO logs (timestamp, msg_type, pax, noise_db, battery, raw_message) VALUES (?, ?, ?, ?, ?, ?)",
                    (timestamp, "OFFLINE", None, None, None, "WATCHDOG_TIMEOUT_2H")
                )
                conn.commit()
            print(f" [{timestamp}] WATCHDOG ALERT: Node offline for over 2 hours! Logged to DB.")
            offline_logged = True

def read_serial_port():
    while True:
        try:
            with serial.serial_for_url(SERIAL_PORT, baudrate=BAUD_RATE, timeout=1) as ser:
                print(f" Connected to {SERIAL_PORT} ({BAUD_RATE} baud). Logging to meshpoint_logs.db...")
                while True:
                    line = ser.readline().decode("utf-8", errors="ignore").strip()
                    if line:
                        parse_and_save(line)
        except Exception as e:
            print(f" Waiting for connection on {SERIAL_PORT} ({e}). Retrying in 3s...")
            time.sleep(3)

if __name__ == "__main__":
    threading.Thread(target=watchdog_loop, daemon=True).start()
    try:
        read_serial_port()
    except KeyboardInterrupt:
        print("\n Gateway stopped.")
        conn.close()