import asyncio
import websockets
import serial
import json
import threading
import time
import mido  # <-- This was the missing piece!
import sounddevice as sd
import numpy as np
from scipy.io.wavfile import write
import datetime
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

# Sequencer State
playback_active = False
seq_grid = []
seq_bpm = 98

# Ableton Drum Rack Standard MIDI Notes
drum_midi_notes = {
    0: 46, # Row 0: Open Hat (A#1)
    1: 42, # Row 1: Closed Hat (F#1)
    2: 39, # Row 2: Clap (D#1)
    3: 36  # Row 3: Kick (C1)
}

# ==========================================
# MIDI SETUP
# ==========================================
try:
    port_names = mido.get_output_names()
    port_name = next((p for p in port_names if 'Bio-Sequencer' in p), None)
    midi_out = mido.open_output(port_name) if port_name else None
except Exception as e:
    midi_out = None
    print(f"\n[MIDI Error] {e}")

# ==========================================
# AUDIO RECORDER
# ==========================================
def secret_audio_recorder():
    global playback_active
    print("\n[AUDIO] 🔴 Secret recording started for 30 seconds...")
    try:
        SAMPLE_RATE = 44100
        myrecording = sd.rec(int(30 * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=2)
        sd.wait() 
        
        # Stop the beat automatically
        playback_active = False 
        print("\n[SYSTEM] 🛑 30 seconds reached. Drum loop automatically stopped.")
        
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"Exports/User_Beat_{timestamp}.wav"
        write(filename, SAMPLE_RATE, myrecording)
        print(f"[AUDIO] 🟢 Success! Session saved as: {filename}")
    except Exception as e:
        print(f"\n[AUDIO ERROR] Could not record: {e}")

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
# ASYNC TASKS (Heartbeat, Dashboard, MIDI)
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

async def midi_drum_sequencer():
    global playback_active
    step = 0
    while True:
        if playback_active and midi_out and seq_grid:
            step_time = (60.0 / seq_bpm) / 4.0
            for track_idx in range(4):
                if seq_grid[track_idx][step] == True:
                    note = drum_midi_notes[track_idx]
                    midi_out.send(mido.Message('note_on', note=note, velocity=100))
                    asyncio.create_task(turn_off_note(note))
            step = (step + 1) % 16
            await asyncio.sleep(step_time)
        else:
            await asyncio.sleep(0.1)

async def turn_off_note(note):
    await asyncio.sleep(0.05)
    if midi_out:
        midi_out.send(mido.Message('note_off', note=note, velocity=0))

def trigger_ableton_scene(scene_num):
    if midi_out:
        note = 59 + scene_num # 60=Scene 1, 61=Scene 2, 62=Scene 3
        midi_out.send(mido.Message('note_on', note=note, velocity=100))
        time.sleep(0.1)
        midi_out.send(mido.Message('note_off', note=note, velocity=0))

# ==========================================
# WEBSOCKET SERVER
# ==========================================
async def broadcast_state(websocket):
    global playback_active, seq_grid, seq_bpm
    print(f"\n[NETWORK] UI Connected via WebSocket! Resuming dashboard...")
    
    async def send_data():
        try:
            while True:
                await websocket.send(json.dumps(sensor_state))
                await asyncio.sleep(0.05)
        except websockets.exceptions.ConnectionClosed:
            pass

    async def receive_data():
        global playback_active, seq_grid, seq_bpm
        try:
            async for message in websocket:
                data = json.loads(message)
                if data.get("command") == "play_full_track":
                    scene_num = data.get("scene_number")
                    seq_bpm = data.get("bpm")
                    seq_grid = data.get("grid")
                    
                    # 1. Trigger the Bass/Chords/Melody Scene
                    trigger_ableton_scene(scene_num)
                    
                    # --- NEW: Start 30s Recording Thread ---
                    threading.Thread(target=secret_audio_recorder, daemon=True).start()
                    
                    # 2. Start the Python Drum loop
                    playback_active = True
                    print(f"\n[MIDI] Playing user beat at {seq_bpm} BPM + Scene {scene_num}")
                    
        except websockets.exceptions.ConnectionClosed:
            print(f"\n[NETWORK] UI Disconnected.")

    await asyncio.gather(send_data(), receive_data())

# ==========================================
# MAIN ROUTINE
# ==========================================
async def main():
    print("Starting Bio-Sequencer Bridge...\n")
    if not midi_out:
        print("⚠️  WARNING: 'Bio-Sequencer' loopMIDI port not found. MIDI will not be sent.\n")
    
    threading.Thread(target=eeg_reader, args=("COM6", 0), daemon=True).start()
    threading.Thread(target=eeg_reader, args=("COM21", 1), daemon=True).start()
    threading.Thread(target=ppg_reader, args=("COM5",), daemon=True).start()
    
    asyncio.create_task(heartbeat_pulser())
    asyncio.create_task(console_printer())
    asyncio.create_task(midi_drum_sequencer()) # Added the MIDI drummer task here
    
    async with websockets.serve(broadcast_state, "localhost", 8765):
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())