import serial
import pygame
import time
import threading
import numpy as np
import sys

COM_PORT = 'COM5'  # Change this to your COM port
BAUD_RATE = 115200

# ========== AUDIO FILE SETTINGS ==========
DRUM_FILE_P1 = "C:\TLY\China\SUStech\Sem 6\Designing with environment\Input Audio\Heartbeat\handclap.mp3"  # Change to your audio file for Participant 1
DRUM_FILE_P2 = "C:\TLY\China\SUStech\Sem 6\Designing with environment\Input Audio\Heartbeat\TR808 clap.mp3"  # Change to your audio file for Participant 2
# Supported formats: .wav, .mp3, .ogg
# ==========================================

class HeartbeatDrumMachine:
    def __init__(self):
        # BPM values
        self.bpm1 = 70
        self.bpm2 = 70
        
        # Drum timing
        self.last_beat_time1 = 0
        self.last_beat_time2 = 0
        
        # Sound parameters
        self.volume1 = 0.8
        self.volume2 = 0.8
        self.pitch1 = 1.0
        self.pitch2 = 1.0
        self.selected = 1
        
        self.running = True
        
        # Initialize audio
        pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=256)
        pygame.mixer.init()
        
        # Load drum sounds from files
        try:
            self.drum1 = pygame.mixer.Sound(DRUM_FILE_P1)
            print(f"✓ Loaded audio file for P1: {DRUM_FILE_P1}")
        except Exception as e:
            print(f"✗ Cannot load {DRUM_FILE_P1}: {e}")
            print("  Using generated drum sound instead")
            self.drum1 = self.create_drum(self.volume1, self.pitch1)
        
        try:
            self.drum2 = pygame.mixer.Sound(DRUM_FILE_P2)
            print(f"✓ Loaded audio file for P2: {DRUM_FILE_P2}")
        except Exception as e:
            print(f"✗ Cannot load {DRUM_FILE_P2}: {e}")
            print("  Using generated drum sound instead")
            self.drum2 = self.create_drum(self.volume2, self.pitch2)
        
        # Test audio
        print("\nTesting audio...")
        test = self.create_drum(0.5, 1.0)
        test.play()
        time.sleep(0.5)
        print("Audio ready\n")
        
        # Connect to Arduino
        try:
            self.arduino = serial.Serial(COM_PORT, BAUD_RATE, timeout=1)
            time.sleep(2)
            print(f"Connected to Arduino on {COM_PORT}\n")
        except Exception as e:
            print(f"Cannot connect to {COM_PORT}: {e}")
            sys.exit(1)
        
        # Start threads
        threading.Thread(target=self.read_serial, daemon=True).start()
        threading.Thread(target=self.play_drums, daemon=True).start()
        threading.Thread(target=self.display_bpm, daemon=True).start()
        
        self.show_controls()
        self.keyboard_control()
    
    def create_drum(self, volume, pitch):
        """Create kick drum sound (fallback if file not found)"""
        sample_rate = 44100
        duration = 0.3
        t = np.linspace(0, duration, int(sample_rate * duration))
        
        freq = 80 * pitch
        wave = np.sin(2 * np.pi * freq * t) * np.exp(-t * 15)
        attack = np.sin(2 * np.pi * 800 * t) * np.exp(-t * 200)
        wave = (wave + attack * 0.3) * np.exp(-t * 8)
        
        if np.max(np.abs(wave)) > 0:
            wave = wave / np.max(np.abs(wave)) * volume
        
        wave_int16 = (wave * 32767).astype(np.int16)
        stereo = np.column_stack((wave_int16, wave_int16))
        return pygame.sndarray.make_sound(stereo)
    
    def update_drum1(self):
        """Update participant 1's drum sound with new volume"""
        try:
            self.drum1 = pygame.mixer.Sound(DRUM_FILE_P1)
            self.drum1.set_volume(self.volume1)
        except:
            self.drum1 = self.create_drum(self.volume1, self.pitch1)
    
    def update_drum2(self):
        """Update participant 2's drum sound with new volume"""
        try:
            self.drum2 = pygame.mixer.Sound(DRUM_FILE_P2)
            self.drum2.set_volume(self.volume2)
        except:
            self.drum2 = self.create_drum(self.volume2, self.pitch2)
    
    def read_serial(self):
        """Read BPM from Arduino"""
        while self.running:
            try:
                if self.arduino and self.arduino.in_waiting:
                    line = self.arduino.readline().decode('utf-8', errors='ignore').strip()
                    
                    if line.startswith('A0:'):
                        bpm = int(line.split(':')[1])
                        if 40 <= bpm <= 200:
                            if bpm != self.bpm1:
                                self.bpm1 = bpm
                                print(f"❤️ P1 BPM changed to: {self.bpm1}")
                    
                    elif line.startswith('A1:'):
                        bpm = int(line.split(':')[1])
                        if 40 <= bpm <= 200:
                            if bpm != self.bpm2:
                                self.bpm2 = bpm
                                print(f"💙 P2 BPM changed to: {self.bpm2}")
            
            except Exception as e:
                pass
            time.sleep(0.01)
    
    def display_bpm(self):
        """Continuously show current BPM every 2 seconds"""
        while self.running:
            print(f"\r❤️ P1: {self.bpm1} BPM  |  💙 P2: {self.bpm2} BPM  |  🔈 Vol: {int(self.volume1*100) if self.selected==1 else int(self.volume2*100)}%  |  🎵 Pitch: {self.pitch1:.1f}x" if self.selected==1 else f"\r❤️ P1: {self.bpm1} BPM  |  💙 P2: {self.bpm2} BPM  |  🔈 Vol: {int(self.volume2*100)}%  |  🎵 Pitch: {self.pitch2:.1f}x", end="", flush=True)
            time.sleep(0.5)
    
    def play_drums(self):
        """Play drums at current BPM"""
        beat_count1 = 0
        beat_count2 = 0
        last_beat_show1 = 0
        last_beat_show2 = 0
        
        while self.running:
            current_time = time.time()
            
            # P1 drum
            interval1 = 60.0 / self.bpm1 if self.bpm1 > 0 else 1.0
            if current_time - self.last_beat_time1 >= interval1:
                # Set volume before playing
                self.drum1.set_volume(self.volume1)
                self.drum1.play()
                beat_count1 += 1
                self.last_beat_time1 = current_time
                
                if current_time - last_beat_show1 >= 2:
                    print(f"\n🥁 P1 DRUM at {self.bpm1} BPM")
                    last_beat_show1 = current_time
            
            # P2 drum
            interval2 = 60.0 / self.bpm2 if self.bpm2 > 0 else 1.0
            if current_time - self.last_beat_time2 >= interval2:
                self.drum2.set_volume(self.volume2)
                self.drum2.play()
                beat_count2 += 1
                self.last_beat_time2 = current_time
                
                if current_time - last_beat_show2 >= 2:
                    print(f"\n🥁 P2 DRUM at {self.bpm2} BPM")
                    last_beat_show2 = current_time
            
            time.sleep(0.005)
    
    def keyboard_control(self):
        """Handle keyboard input"""
        try:
            import msvcrt
            
            while self.running:
                if msvcrt.kbhit():
                    key = msvcrt.getch()
                    
                    if key == b'1':
                        self.selected = 1
                        print(f"\n🎯 Selected: PARTICIPANT 1 (Current BPM: {self.bpm1})")
                    
                    elif key == b'2':
                        self.selected = 2
                        print(f"\n🎯 Selected: PARTICIPANT 2 (Current BPM: {self.bpm2})")
                    
                    elif key == b'\xe0':
                        key2 = msvcrt.getch()
                        
                        if key2 == b'H':  # Up - Volume up
                            if self.selected == 1:
                                self.volume1 = min(1.0, self.volume1 + 0.05)
                                self.update_drum1()
                                print(f"\n🔊 P1 Volume: {int(self.volume1*100)}%")
                            else:
                                self.volume2 = min(1.0, self.volume2 + 0.05)
                                self.update_drum2()
                                print(f"\n🔊 P2 Volume: {int(self.volume2*100)}%")
                        
                        elif key2 == b'P':  # Down - Volume down
                            if self.selected == 1:
                                self.volume1 = max(0.1, self.volume1 - 0.05)
                                self.update_drum1()
                                print(f"\n🔊 P1 Volume: {int(self.volume1*100)}%")
                            else:
                                self.volume2 = max(0.1, self.volume2 - 0.05)
                                self.update_drum2()
                                print(f"\n🔊 P2 Volume: {int(self.volume2*100)}%")
                        
                        elif key2 == b'M':  # Right - Pitch up
                            if self.selected == 1:
                                self.pitch1 = min(2.0, self.pitch1 + 0.1)
                                self.update_drum1()
                                print(f"\n🎵 P1 Pitch: {self.pitch1:.1f}x (Note: Pitch change may not affect audio files)")
                            else:
                                self.pitch2 = min(2.0, self.pitch2 + 0.1)
                                self.update_drum2()
                                print(f"\n🎵 P2 Pitch: {self.pitch2:.1f}x (Note: Pitch change may not affect audio files)")
                        
                        elif key2 == b'K':  # Left - Pitch down
                            if self.selected == 1:
                                self.pitch1 = max(0.5, self.pitch1 - 0.1)
                                self.update_drum1()
                                print(f"\n🎵 P1 Pitch: {self.pitch1:.1f}x (Note: Pitch change may not affect audio files)")
                            else:
                                self.pitch2 = max(0.5, self.pitch2 - 0.1)
                                self.update_drum2()
                                print(f"\n🎵 P2 Pitch: {self.pitch2:.1f}x (Note: Pitch change may not affect audio files)")
                    
                    elif key == b's' or key == b'S':
                        self.show_status()
                    
                    time.sleep(0.1)
        except ImportError:
            print("Keyboard control only works on Windows")
    
    def show_status(self):
        """Display current status"""
        print(f"\n{'='*50}")
        print("CURRENT STATUS")
        print(f"{'='*50}")
        print(f"\n❤️ PARTICIPANT 1:")
        print(f"   Current BPM: {self.bpm1}")
        print(f"   Volume: {int(self.volume1*100)}%")
        print(f"   Audio File: {DRUM_FILE_P1}")
        print(f"\n💙 PARTICIPANT 2:")
        print(f"   Current BPM: {self.bpm2}")
        print(f"   Volume: {int(self.volume2*100)}%")
        print(f"   Audio File: {DRUM_FILE_P2}")
        print(f"\n🎮 Selected: Participant {self.selected}")
        print(f"{'='*50}\n")
    
    def show_controls(self):
        """Show controls"""
        print(f"{'='*60}")
        print("🥁 TWO-PERSON HEARTBEAT DRUM MACHINE")
        print(f"{'='*60}")
        print(f"\nAUDIO FILES:")
        print(f"   P1: {DRUM_FILE_P1}")
        print(f"   P2: {DRUM_FILE_P2}")
        print("\nCONTROLS:")
        print("   1 - Select Participant 1")
        print("   2 - Select Participant 2")
        print("   ↑/↓ - Volume up/down")
        print("   ←/→ - Pitch up/down (generated sounds only)")
        print("   S - Show status")
        print("\n💡 Place your audio files in the same folder as this script")
        print(f"{'='*60}\n")
        print("Waiting for BPM data from Arduino...\n")

if __name__ == "__main__":
    app = HeartbeatDrumMachine()
    try:
        while app.running:
            time.sleep(1)
    except KeyboardInterrupt:
        app.running = False
        pygame.quit()
        if app.arduino:
            app.arduino.close()
        print("\n👋 Goodbye!")
        sys.exit(0)