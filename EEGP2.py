import serial
import numpy as np
import sounddevice as sd
import time
import threading
import msvcrt

# =========================
# SERIAL
# =========================
ser = serial.Serial("COM18", 57600)

# =========================
# EEG STATE
# =========================
state = {
    "delta": 0,
    "theta": 0,
    "lowAlpha": 0,
    "highAlpha": 0,
    "lowBeta": 0,
    "highBeta": 0,
    "lowGamma": 0,
    "midGamma": 0,
    "attention": 0,
    "meditation": 0,
    "poorSignal": 0,
    "rawValue": 0
}

# =========================
# PENTATONIC SCALE (do re mi so la)
# =========================
# Using lower frequencies for bass/pleasant sound
notes = {
    "do": 130.81,   # C3
    "re": 146.83,   # D3
    "mi": 164.81,   # E3
    "so": 196.00,   # G3
    "la": 220.00    # A3
}

note_names = ["do", "re", "mi", "so", "la"]
step = 0
last_update = 0

# =========================
# VOLUME CONTROL
# =========================
master_volume = 0.5      # 0.0 to 1.0
volume_step = 0.05
running = True

# Choose which controls volume:
# "attention" = attention level (0-100)
# "meditation" = meditation level (0-100)
# "band" = current EEG band value
# "mix" = attention + meditation
VOLUME_MODE = "attention"  # Change to "meditation", "band", or "mix"

# =========================
# SAFE READ PACKET
# =========================
def read_packet():
    while True:
        if ser.read() == b'\xaa':
            if ser.read() == b'\xaa':
                length = ser.read()[0]
                payload = ser.read(length)
                checksum = ser.read()[0]

                if len(payload) == length and (~sum(payload) & 0xFF) == checksum:
                    return payload

# =========================
# PARSER
# =========================
def parse(payload):
    i = 0

    while i < len(payload):
        code = payload[i]

        if code == 0x02 and i+1 < len(payload):
            state["poorSignal"] = payload[i+1]
            i += 2
        elif code == 0x04 and i+1 < len(payload):
            state["attention"] = payload[i+1]
            i += 2
        elif code == 0x05 and i+1 < len(payload):
            state["meditation"] = payload[i+1]
            i += 2
        elif code == 0x83:
            if i+1 >= len(payload):
                break
            length = payload[i+1]
            if i+2+length <= len(payload):
                bands_raw = payload[i+2:i+2+length]
                names = ["delta", "theta", "lowAlpha", "highAlpha", "lowBeta", "highBeta", "lowGamma", "midGamma"]
                for j in range(0, min(len(names)*3, len(bands_raw)), 3):
                    val = (bands_raw[j] << 16) | (bands_raw[j+1] << 8) | bands_raw[j+2]
                    state[names[j//3]] = val
            i += 2 + length
        else:
            i += 1

# =========================
# GET VOLUME FROM EEG
# =========================
def get_volume():
    """Calculate volume based on selected mode (0 to 1)"""
    
    if VOLUME_MODE == "attention":
        # Attention is 0-100
        volume = state["attention"] / 100.0
        
    elif VOLUME_MODE == "meditation":
        # Meditation is 0-100
        volume = state["meditation"] / 100.0
        
    elif VOLUME_MODE == "mix":
        # Mix attention and meditation
        volume = (state["attention"] + state["meditation"]) / 200.0
        
    else:  # "band" mode - use current band strength
        # Get current band being played
        band_name = note_names[step % len(note_names)]
        # Map band value (0-1,000,000+) to volume (0-1)
        band_value = state.get(band_name, 0)
        volume = min(band_value / 1_000_000, 1.0)
    
    # Clamp to 0-1
    return min(max(volume, 0), 1)

# =========================
# AUDIO SETTINGS
# =========================
sr = 44100
phase = 0

# =========================
# KEYBOARD LISTENER
# =========================
def keyboard_listener():
    global master_volume, running, VOLUME_MODE
    
    print(f"\n{'='*50}")
    print(f"🎵 EEG Pentatonic Music")
    print(f"{'='*50}")
    print(f"   Notes: do, re, mi, so, la")
    print(f"   Volume Mode: {VOLUME_MODE.upper()}")
    print(f"")
    print(f"   【W】 Master Volume UP")
    print(f"   【S】 Master Volume DOWN")
    print(f"   【A】 Switch to ATTENTION mode")
    print(f"   【M】 Switch to MEDITATION mode")
    print(f"   【B】 Switch to BAND mode")
    print(f"   【X】 Mix mode")
    print(f"   【Q】 Quit")
    print(f"")
    print(f"   Current master volume: {int(master_volume * 100)}%")
    print(f"{'='*50}\n")
    
    while running:
        try:
            if msvcrt.kbhit():
                key = msvcrt.getch()
                
                # Volume controls
                if key == b'w' or key == b'W':
                    master_volume = min(1.0, master_volume + volume_step)
                    print(f"🔊 Master Volume: {int(master_volume * 100)}%")
                
                elif key == b's' or key == b'S':
                    master_volume = max(0.0, master_volume - volume_step)
                    print(f"🔈 Master Volume: {int(master_volume * 100)}%")
                
                # Mode switching
                elif key == b'a' or key == b'A':
                    VOLUME_MODE = "attention"
                    print(f"\n🎯 Mode: ATTENTION - Volume follows your focus level")
                
                elif key == b'm' or key == b'M':
                    VOLUME_MODE = "meditation"
                    print(f"\n🧘 Mode: MEDITATION - Volume follows your relaxation level")
                
                elif key == b'b' or key == b'B':
                    VOLUME_MODE = "band"
                    print(f"\n🎵 Mode: BAND - Volume follows EEG band strength")
                
                elif key == b'x' or key == b'X':
                    VOLUME_MODE = "mix"
                    print(f"\n🔄 Mode: MIX - Volume = (attention + meditation)/2")
                
                elif key == b'q' or key == b'Q':
                    print("\n👋 Quitting...")
                    running = False
                    break
                
        except:
            pass
        
        time.sleep(0.05)

# =========================
# AUDIO CALLBACK
# =========================
def audio(outdata, frames, time_info, status):
    global phase, step, master_volume

    t = (np.arange(frames) + phase) / sr

    # Get current note
    note_name = note_names[step % len(note_names)]
    freq = notes[note_name]

    # Get volume from EEG
    volume = get_volume()

    # Generate sine wave
    wave = np.sin(2 * np.pi * freq * t) * volume

    # Smooth envelope
    wave *= np.hanning(frames)

    # Apply master volume
    GAIN = 5.0  # Reduced gain for cleaner sound
    wave = wave * GAIN * master_volume

    # Safety limiter
    wave = np.tanh(wave)

    outdata[:] = wave.reshape(-1, 1)

    phase += frames

# =========================
# STREAM
# =========================
stream = sd.OutputStream(
    samplerate=sr,
    channels=1,
    blocksize=1024,
    callback=audio
)

stream.start()

print("="*50)
print("🎵 EEG Pentatonic Music Started")
print("   Notes looping: do → re → mi → so → la → do...")
print("="*50)

# =========================
# START KEYBOARD THREAD
# =========================
key_thread = threading.Thread(target=keyboard_listener, daemon=True)
key_thread.start()

# =========================
# MAIN LOOP
# =========================
try:
    while running:
        payload = read_packet()
        parse(payload)

        # Change note every 300ms (about 200 BPM)
        if time.time() - last_update > 0.3:
            step += 1
            last_update = time.time()

            note = note_names[step % len(note_names)]
            volume = get_volume()
            
            # Show status
            if VOLUME_MODE == "attention":
                print(f"🎵 {note:3} | Attention: {state['attention']:3}% → Volume: {volume:.2f}")
            elif VOLUME_MODE == "meditation":
                print(f"🎵 {note:3} | Meditation: {state['meditation']:3}% → Volume: {volume:.2f}")
            elif VOLUME_MODE == "mix":
                print(f"🎵 {note:3} | A:{state['attention']:3}% M:{state['meditation']:3}% → Vol: {volume:.2f}")
            else:
                band_value = state.get(note, 0)
                print(f"🎵 {note:3} | {note} value: {band_value:8} → Volume: {volume:.2f}")

except KeyboardInterrupt:
    print("\nStopped by user")

finally:
    running = False
    stream.stop()
    ser.close()
    print("Program ended")