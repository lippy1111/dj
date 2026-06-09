import asyncio
import websockets
import serial
import json
import threading
import socket
from http.server import SimpleHTTPRequestHandler, HTTPServer
import time
import os

# ==========================================
# SETUP EXPORTS FOLDER
# ==========================================
if not os.path.exists('Exports'):
    os.makedirs('Exports')

# ==========================================
# GLOBAL STATE
# ==========================================
sensor_state = {
    0: False, # EEG P1
    1: False, # EEG P2
    2: False, # PPG P1
    3: False  # PPG P2
}

current_bpm = {1: 0, 2: 0}
current_attention = {1: 0, 2: 0}

# ==========================================
# SERIAL READERS
# ==========================================
def eeg_reader(port, track_idx):
    player_num = 1 if track_idx == 0 else 2
    try:
        ser = serial.Serial(port, 57600)
        print(f"[{port}] EEG Connected for Participant {player_num}")
        
        def read_packet():
            while True:
                if ser.read() == b'\xaa' and ser.read() == b'\xaa':
                    length_bytes = ser.read()
                    if not length_bytes: continue
                    length = length_bytes[0]
                    
                    payload = ser.read(length)
                    if len(payload) != length: continue
                    
                    checksum_bytes = ser.read()
                    if not checksum_bytes: continue
                    checksum = checksum_bytes[0]

                    if (~sum(payload) & 0xFF) == checksum:
                        return payload

        while True:
            payload = read_packet()
            if payload:
                i = 0
                while i < len(payload):
                    code = payload[i]

                    if code == 0x02 and i+1 < len(payload):
                        i += 2 
                    elif code == 0x04 and i+1 < len(payload):
                        attention = payload[i+1]
                        current_attention[player_num] = attention
                        sensor_state[track_idx] = (attention > 50) # THRESHOLD
                        i += 2
                    elif code == 0x05 and i+1 < len(payload):
                        i += 2
                    elif code == 0x83:
                        if i+1 >= len(payload): break
                        band_length = payload[i+1]
                        i += 2 + band_length
                    else:
                        i += 1
    except Exception as e:
        print(f"\n[{port}] EEG Error: {e}")

def ppg_reader(port):
    try:
        ser = serial.Serial(port, 115200, timeout=1)
        print(f"[{port}] PPG Arduino Connected")
        while True:
            if ser.in_waiting:
                line = ser.readline().decode('utf-8', errors='ignore').strip()
                if line.startswith('A0:'):
                    current_bpm[1] = int(line.split(':')[1])
                elif line.startswith('A1:'):
                    current_bpm[2] = int(line.split(':')[1])
            time.sleep(0.01)
    except Exception as e:
        print(f"\n[{port}] PPG Error: {e}")

# ==========================================
# ASYNC TASKS (Heartbeat & Dashboard)
# ==========================================
async def heartbeat_pulser():
    last_beat = {1: time.time(), 2: time.time()}
    while True:
        now = time.time()
        for p in [1, 2]:
            if current_bpm[p] > 0:
                interval = 60.0 / current_bpm[p]
                if now - last_beat[p] >= interval:
                    track_idx = p + 1 # Maps P1 to index 2, P2 to index 3
                    sensor_state[track_idx] = True
                    last_beat[p] = now
                    asyncio.create_task(reset_pulse(track_idx))
        await asyncio.sleep(0.01)

async def reset_pulse(track_idx):
    await asyncio.sleep(0.1) 
    sensor_state[track_idx] = False

async def console_printer():
    await asyncio.sleep(2)
    print("\n" + "="*60)
    print(" LIVE BIO-DATA DASHBOARD ")
    print("="*60)
    while True:
        status = f"\r❤️  P1 [ BPM: {current_bpm[1]:3} | ATT: {current_attention[1]:3}% ]    💙 P2 [ BPM: {current_bpm[2]:3} | ATT: {current_attention[2]:3}% ]"
        print(status, end="", flush=True)
        await asyncio.sleep(0.2)

# ==========================================
# WEBSOCKET SERVER
# ==========================================
async def broadcast_state(websocket):
    print(f"\n[NETWORK] UI Connected via WebSocket! Resuming dashboard...")
    
    async def send_data():
        try:
            while True:
                await websocket.send(json.dumps(sensor_state))
                await asyncio.sleep(0.05)
        except websockets.exceptions.ConnectionClosed:
            pass

    async def receive_data():
        # Keeps the listener alive so the connection doesn't drop
        try:
            async for message in websocket:
                pass
        except websockets.exceptions.ConnectionClosed:
            print(f"\n[NETWORK] UI Disconnected.")

    await asyncio.gather(send_data(), receive_data())


# ==========================================
# LOCAL NETWORK FILE SERVER
# ==========================================
def get_local_ip():
    """Tricks the OS into revealing its current Wi-Fi IP address."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        return s.getsockname()[0]
    except Exception:
        return '127.0.0.1'
    finally:
        s.close()

class AudioUploadHandler(SimpleHTTPRequestHandler):
    def do_OPTIONS(self):
        # Bypasses browser CORS security blocks
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', '*') # <--- ADD THIS LINE
        self.end_headers()

    def do_POST(self):
        if self.path == '/upload':
            length = int(self.headers.get('Content-Length', 0))
            file_data = self.rfile.read(length)
            
            # Save the file with a unique timestamp
            filename = f"BioBeat_Mix_{int(time.time())}.webm"
            filepath = os.path.join('Exports', filename)
            
            with open(filepath, 'wb') as f:
                f.write(file_data)
            
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            
            # Send the exact download URL back to the JavaScript
            ip = get_local_ip()
            download_url = f"http://{ip}:8000/Exports/{filename}"
            self.wfile.write(json.dumps({"url": download_url}).encode('utf-8'))
    
    def log_message(self, format, *args):
        pass # Prevents the console from getting spammed with HTTP logs

def start_file_server():
    server = HTTPServer(('0.0.0.0', 8000), AudioUploadHandler)
    print(f"[FILE SERVER] Active. Audience phones will connect to: http://{get_local_ip()}:8000")
    server.serve_forever()


# ==========================================
# MAIN ROUTINE
# ==========================================
async def main():
    
    print("Starting Bio-Sequencer Bridge...\n")
    
    # NOTE: Double check your COM ports before your final presentation!
    threading.Thread(target=start_file_server, daemon=True).start()
    threading.Thread(target=eeg_reader, args=("COM6", 0), daemon=True).start()
    threading.Thread(target=eeg_reader, args=("COM21", 1), daemon=True).start()
    threading.Thread(target=ppg_reader, args=("COM5",), daemon=True).start()
    
    asyncio.create_task(heartbeat_pulser())
    asyncio.create_task(console_printer())
    
    async with websockets.serve(broadcast_state, "localhost", 8765):
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())