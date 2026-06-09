import serial
import numpy as np
import sounddevice as sd
import time
import threading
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

# order of musical scanning
bands = [
    "delta",
    "theta",
    "lowAlpha",
    "highAlpha",
    "lowBeta",
    "highBeta",
    "lowGamma",
    "midGamma"
]

step = 0
last_update = 0

# =========================
# VOLUME CONTROL
# =========================
master_volume = 0.5      # 0.0 to 1.0 (50% default)
volume_step = 0.05
running = True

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
# PARSER (ROBUST)
# =========================
def parse(payload):
    i = 0

    while i < len(payload):
        code = payload[i]

        # signal quality
        if code == 0x02 and i+1 < len(payload):
            state["poorSignal"] = payload[i+1]
            i += 2

        # attention
        elif code == 0x04 and i+1 < len(payload):
            state["attention"] = payload[i+1]
            i += 2

        # meditation
        elif code == 0x05 and i+1 < len(payload):
            state["meditation"] = payload[i+1]
            i += 2

        # EEG bands
        elif code == 0x83:
            if i+1 >= len(payload):
                break

            length = payload[i+1]

            if i+2+length <= len(payload):
                bands_raw = payload[i+2:i+2+length]

                names = [
                    "delta", "theta",
                    "lowAlpha", "highAlpha",
                    "lowBeta", "highBeta",
                    "lowGamma", "midGamma"
                ]

                for j in range(0, min(len(names)*3, len(bands_raw)), 3):
                    val = (bands_raw[j] << 16) | (bands_raw[j+1] << 8) | bands_raw[j+2]
                    state[names[j//3]] = val

            i += 2 + length

        else:
            i += 1

# =========================
# AUDIO SETTINGS
# =========================
sr = 44100
phase = 0

base_notes = {
    "delta": 110,      # deep bass
    "theta": 146,
    "lowAlpha": 220,
    "highAlpha": 261,
    "lowBeta": 330,
    "highBeta": 392,
    "lowGamma": 440,
    "midGamma": 523
}

def norm(x):
    return min(x / 1_000_000, 1.0)

# =========================
# KEYBOARD LISTENER
# =========================
def keyboard_listener():
    global master_volume, running
    
    print("\n🎛️  Volume Controls:")
    print("   【W】 Increase volume")
    print("   【S】 Decrease volume")
    print("   【Q】 Quit program")
    print(f"   Current volume: {int(master_volume * 100)}%\n")
    
    while running:
        try:
            if msvcrt.kbhit():
                key = msvcrt.getch()
                
                # W - volume up
                if key == b'w' or key == b'W':
                    master_volume = min(1.0, master_volume + volume_step)
                    print(f"🔊 Master Volume: {int(master_volume * 100)}%")
                
                # S - volume down
                elif key == b's' or key == b'S':
                    master_volume = max(0.0, master_volume - volume_step)
                    print(f"🔈 Master Volume: {int(master_volume * 100)}%")
                
                # Q - quit
                elif key == b'q' or key == b'Q':
                    print("\n👋 Quitting...")
                    running = False
                    break
                
        except:
            pass
        
        time.sleep(0.05)

# =========================
# AUDIO CALLBACK (SEQUENCED)
# =========================
def audio(outdata, frames, time_info, status):
    global phase, step, master_volume

    t = (np.arange(frames) + phase) / sr

    band = bands[step % len(bands)]
    value = state.get(band, 0)

    # normalize EEG value (intensity controls volume)
    intensity = min(value / 1_000_000, 1.0)

    freq = base_notes[band]

    # Base wave with intensity-based amplitude
    wave = np.sin(2 * np.pi * freq * t) * intensity

    # smooth envelope
    wave *= np.hanning(frames)

    # =========================
    # APPLY MASTER VOLUME (separate from intensity)
    # =========================
    GAIN = 8.0
    wave = wave * GAIN * master_volume

    # safety limiter (prevents speaker distortion)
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
print("🎵 EEG Music Started (Sequenced Mode)")
print("="*50)
print("   Volume controls: W (up) / S (down)")
print("   Quit: Q")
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

        # rotate only once per 300ms → musical beat
        if time.time() - last_update > 0.3:
            step += 1
            last_update = time.time()

            b = bands[step % len(bands)]
            print(f"step={step} band={b} value={state[b]} intensity={state[b]/1_000_000:.2f}")

except KeyboardInterrupt:
    print("\nStopped by user")

finally:
    running = False
    stream.stop()
    ser.close()
    print("Program ended")