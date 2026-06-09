import serial
import time

COM_PORT = 'COM5'
BAUD_RATE = 115200

try:
    arduino = serial.Serial(COM_PORT, BAUD_RATE, timeout=1)
    time.sleep(2)
    print(f"Connected to {COM_PORT}")
    print("="*50)
    print("RAW Serial Monitor - Press Ctrl+C to stop")
    print("="*50)
    
    while True:
        if arduino.in_waiting:
            line = arduino.readline().decode('utf-8', errors='ignore').strip()
            if line:
                print(f"RAW: '{line}'")
        
except KeyboardInterrupt:
    print("\nStopped")
except Exception as e:
    print(f"Error: {e}")
finally:
    if 'arduino' in locals():
        arduino.close()