import pygame

# =========================
# AUDIO INIT
# =========================
pygame.mixer.init()

music_path = r"C:\TLY\China\SUStech\Sem 6\Designing with environment\Songs\the_mountain-sad-sad-music-512361.wav"

sound = pygame.mixer.Sound(music_path)
channel = sound.play(loops=-1)

if channel is None:
    print("Audio failed to start")
    exit()

print("\n🎧 Volume Test Mode")
print("Enter volume between 0.0 and 1.0 (e.g. 0.2, 0.5, 1.0)")
print("Type 'exit' to quit\n")

# =========================
# LOOP INPUT
# =========================
while True:
    user_input = input("Set volume: ")

    if user_input.lower() == "exit":
        break

    try:
        volume = float(user_input)

        # clamp safety
        if volume < 0:
            volume = 0
        if volume > 1:
            volume = 1

        channel.set_volume(volume)

        print(f"🔊 Volume set to: {volume:.2f}")

    except ValueError:
        print("❌ Invalid input. Enter a number between 0.0 and 1.0")

pygame.mixer.quit()