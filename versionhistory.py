import serial
import pygame
import time

# =========================
# SERIAL
# =========================
ser = serial.Serial('COM6', 57600)

# =========================
# AUDIO
# =========================
pygame.mixer.init()

music_path = r"C:\TLY\China\SUStech\Sem 6\Designing with environment\Songs\the_mountain-sad-sad-music-512361.wav"

pygame.mixer.music.load(music_path)
pygame.mixer.music.play(-1)

# =========================
# STATE
# =========================
brain = {
    "delta": 0,
    "theta": 0,
    "low_alpha": 0,
    "high_alpha": 0,
    "low_beta": 0,
    "high_beta": 0,
    "low_gamma": 0
}

# =========================
# READ PACKET
# =========================
def read_packet():
    while True:
        if ser.read() == b'\xaa':
            if ser.read() == b'\xaa':
                length = ser.read()[0]
                payload = ser.read(length)
                checksum = ser.read()[0]

                if len(payload) == length:
                    if (~sum(payload) & 0xFF) == checksum:
                        return payload

# =========================
# PARSE ALL BANDS
# =========================
def parse_payload(payload):
    i = 0

    while i < len(payload):
        code = payload[i]

        # EEG power bands
        if code == 0x83:
            if i + 1 >= len(payload):
                break

            length = payload[i+1]

            if i + 2 + length <= len(payload):
                bands = payload[i+2:i+2+length]

                names = [
                    "delta", "theta",
                    "low_alpha", "high_alpha",
                    "low_beta", "high_beta",
                    "low_gamma", "mid_gamma"
                ]

                for j in range(min(len(names), len(bands)//3)):
                    # 3 bytes per band → convert to int
                    value = (
                        (bands[j*3] << 16) |
                        (bands[j*3 + 1] << 8) |
                        (bands[j*3 + 2])
                    )
                    brain[names[j]] = value

            i += 2 + length
        else:
            i += 1

# =========================
# MAIN LOOP
# =========================
try:
    while True:
        payload = read_packet()
        parse_payload(payload)

        # =========================
        # COMBINE ALL BRAIN ENERGY
        # =========================
        total = (
            brain["delta"] +
            brain["theta"] +
            brain["low_alpha"] +
            brain["high_alpha"] +
            brain["low_beta"] +
            brain["high_beta"] +
            brain["low_gamma"]
        )

        # normalize (these numbers are HUGE)
        energy = total / 1000000.0

        # exaggerate changes HARD
        energy = energy ** 0.3

        # clamp
        volume = max(0.0, min(energy, 1.0))

        pygame.mixer.music.set_volume(volume)

        # =========================
        # DEBUG
        # =========================
        print(f"ENERGY: {energy:.3f} | VOLUME: {volume:.3f}")

        time.sleep(0.05)

except KeyboardInterrupt:
    print("Stopped")
    ser.close()
    pygame.mixer.quit()