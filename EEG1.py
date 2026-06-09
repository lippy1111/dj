import serial
import numpy as np
import sounddevice as sd
import time
import threading
import random
import msvcrt

# =========================
# SERIAL
# =========================
ser = serial.Serial("COM6", 57600)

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
# BASE PENTATONIC SCALE (do re mi so la)
# =========================
base_notes = {
    "do": 130.81,   # C3
    "re": 146.83,   # D3
    "mi": 164.81,   # E3
    "so": 196.00,   # G3
    "la": 220.00    # A3
}

note_names = ["do", "re", "mi", "so", "la"]

# =========================
# PITCH CONTROL
# =========================
pitch_semitones = 0  # Number of semitones to transpose (-12 to +12)
pitch_step = 1       # Change by 1 semitone per key press

def get_transposed_freq(base_freq, semitones):
    """Transpose frequency by number of semitones"""
    # 1 semitone = 2^(1/12) ≈ 1.05946
    return base_freq * (2 ** (semitones / 12.0))

# =========================
# RANDOM NOTE GENERATION
# =========================
note_interval = 0.3  # Time between notes (seconds)
last_note_time = 0
current_note = "do"

# =========================
# VOLUME CONTROL
# =========================
master_volume = 0.5
volume_step = 0.05
running = True

# Volume mode
VOLUME_MODE = "attention"  # "attention", "meditation", "band", "mix"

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
        volume = state["attention"] / 100.0
        
    elif VOLUME_MODE == "meditation":
        volume = state["meditation"] / 100.0
        
    elif VOLUME_MODE == "mix":
        volume = (state["attention"] + state["meditation"]) / 200.0
        
    else:  # "band" mode
        random_band = random.choice(["delta", "theta", "lowAlpha", "highAlpha", "lowBeta", "highBeta", "lowGamma", "midGamma"])
        band_value = state.get(random_band, 0)
        volume = min(band_value / 1_000_000, 1.0)
    
    return min(max(volume, 0), 1)

# =========================
# KEYBOARD LISTENER
# =========================
def keyboard_listener():
    global master_volume, running, VOLUME_MODE, note_interval, pitch_semitones
    
    print(f"\n{'='*50}")
    print(f"🎲 RANDOM EEG Pentatonic Music (with PITCH CONTROL)")
    print(f"{'='*50}")
    print(f"   Notes: do, re, mi, so, la (COMPLETELY RANDOM!)")
    print(f"   Volume Mode: {VOLUME_MODE.upper()}")
    print(f"")
    print(f"   🔊 VOLUME CONTROLS:")
    print(f"      【W】 Volume UP")
    print(f"      【S】 Volume DOWN")
    print(f"")
    print(f"   🎵 PITCH CONTROLS:")
    print(f"      【A】 Pitch DOWN (lower/deeper)")
    print(f"      【D】 Pitch UP (higher/brighter)")
    print(f"")
    print(f"   🧠 EEG MODES:")
    print(f"      【A】 ATTENTION mode")
    print(f"      【M】 MEDITATION mode")
    print(f"      【B】 BAND mode")
    print(f"      【X】 MIX mode")
    print(f"")
    print(f"   ⚡ SPEED CONTROLS:")
    print(f"      【+】 Faster notes")
    print(f"      【-】 Slower notes")
    print(f"")
    print(f"   【Q】 Quit")
    print(f"")
    print(f"   Current master volume: {int(master_volume * 100)}%")
    print(f"   Current pitch: {pitch_semitones:+d} semitones")
    print(f"   Current note interval: {note_interval:.2f}s")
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
                
                # Pitch controls (A and D)
                elif key == b'a' or key == b'A':
                    # Make sure we're not conflicting with mode switch
                    # We'll use lowercase a for pitch, uppercase A for mode
                    if VOLUME_MODE == "attention":
                        # If currently in attention mode, treat as pitch down
                        pitch_semitones = max(-12, pitch_semitones - pitch_step)
                        print(f"🎵 Pitch DOWN: {pitch_semitones:+d} semitones (lower/deeper)")
                    else:
                        pitch_semitones = max(-12, pitch_semitones - pitch_step)
                        print(f"🎵 Pitch DOWN: {pitch_semitones:+d} semitones (lower/deeper)")
                
                elif key == b'd' or key == b'D':
                    pitch_semitones = min(12, pitch_semitones + pitch_step)
                    print(f"🎵 Pitch UP: {pitch_semitones:+d} semitones (higher/brighter)")
                
                # Mode switching (use shift or different keys to avoid conflict)
                # Using capital letters for mode switches (Shift + key)
                elif key == b'A':  # Shift+A for Attention mode
                    VOLUME_MODE = "attention"
                    print(f"\n🎯 Mode: ATTENTION - Volume follows your focus level")
                
                elif key == b'M':  # Shift+M for Meditation mode
                    VOLUME_MODE = "meditation"
                    print(f"\n🧘 Mode: MEDITATION - Volume follows your relaxation level")
                
                elif key == b'B':  # Shift+B for Band mode
                    VOLUME_MODE = "band"
                    print(f"\n🎵 Mode: BAND - Volume follows random EEG band strength")
                
                elif key == b'X':  # Shift+X for Mix mode
                    VOLUME_MODE = "mix"
                    print(f"\n🔄 Mode: MIX - Volume = (attention + meditation)/2")
                
                # Speed controls
                elif key == b'+' or key == b'=':
                    note_interval = max(0.1, note_interval - 0.05)
                    print(f"⚡ Note speed: {note_interval:.2f}s between notes (faster)")
                
                elif key == b'-' or key == b'_':
                    note_interval = min(2.0, note_interval + 0.05)
                    print(f"🐢 Note speed: {note_interval:.2f}s between notes (slower)")
                
                # Reset pitch to 0
                elif key == b'r' or key == b'R':
                    pitch_semitones = 0
                    print(f"🎵 Pitch RESET to 0 semitones (original pitch)")
                
                elif key == b'q' or key == b'Q':
                    print("\n👋 Quitting...")
                    running = False
                    break
                
        except:
            pass
        
        time.sleep(0.05)

# =========================
# AUDIO SETTINGS
# =========================
sr = 44100
phase = 0

# =========================
# AUDIO CALLBACK
# =========================
def audio(outdata, frames, time_info, status):
    global phase, current_note, master_volume, pitch_semitones

    t = (np.arange(frames) + phase) / sr

    # Get base frequency of current random note
    base_freq = base_notes[current_note]
    
    # Apply pitch transposition
    freq = get_transposed_freq(base_freq, pitch_semitones)

    # Get volume from EEG
    volume = get_volume()

    # Generate sine wave
    wave = np.sin(2 * np.pi * freq * t) * volume

    # Smooth envelope
    wave *= np.hanning(frames)

    # Apply master volume
    GAIN = 5.0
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
print("🎲 RANDOM EEG Pentatonic Music Started")
print("   Notes are COMPLETELY RANDOM: do, re, mi, so, la")
print("   Volume is controlled by your EEG")
print("   Use A/D keys to control pitch in real-time!")
print("="*50)

# =========================
# START KEYBOARD THREAD
# =========================
key_thread = threading.Thread(target=keyboard_listener, daemon=True)
key_thread.start()

# =========================
# MAIN LOOP - RANDOM NOTES
# =========================
note_count = 0
last_display_time = 0

try:
    while running:
        payload = read_packet()
        parse(payload)

        current_time = time.time()
        
        # Generate random note at intervals
        if current_time - last_note_time >= note_interval:
            # Pick a COMPLETELY RANDOM note
            current_note = random.choice(note_names)
            last_note_time = current_time
            note_count += 1
            
            volume = get_volume()
            
            # Calculate actual frequency being played
            actual_freq = get_transposed_freq(base_notes[current_note], pitch_semitones)
            
            # Show status (limit to avoid spam)
            if current_time - last_display_time > 0.5:
                if VOLUME_MODE == "attention":
                    print(f"🎲 {current_note:3} ({actual_freq:.1f}Hz) | Att:{state['attention']:3}% → Vol:{volume:.2f} | Pitch:{pitch_semitones:+d}")
                elif VOLUME_MODE == "meditation":
                    print(f"🎲 {current_note:3} ({actual_freq:.1f}Hz) | Med:{state['meditation']:3}% → Vol:{volume:.2f} | Pitch:{pitch_semitones:+d}")
                elif VOLUME_MODE == "mix":
                    print(f"🎲 {current_note:3} ({actual_freq:.1f}Hz) | A:{state['attention']:3}% M:{state['meditation']:3}% → Vol:{volume:.2f} | Pitch:{pitch_semitones:+d}")
                else:
                    print(f"🎲 {current_note:3} ({actual_freq:.1f}Hz) | Volume:{volume:.2f} | Pitch:{pitch_semitones:+d}")
                
                last_display_time = current_time

except KeyboardInterrupt:
    print("\nStopped by user")

finally:
    running = False
    stream.stop()
    ser.close()
    print(f"\nProgram ended - {note_count} random notes played")