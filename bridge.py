import serial
import time

# 配置
ARDUINO_PORT = 'COM5'      # Arduino 实际连接的端口
VIRTUAL_PORT = 'COM13'      # 虚拟串口对中的一个
BAUD_RATE = 115200

print("正在连接...")

# 连接 Arduino
arduino = serial.Serial(ARDUINO_PORT, BAUD_RATE, timeout=1)
time.sleep(2)
print(f"✓ 已连接到 Arduino ({ARDUINO_PORT})")

# 连接虚拟串口
virtual = serial.Serial(VIRTUAL_PORT, BAUD_RATE, timeout=1)
time.sleep(1)
print(f"✓ 已连接到虚拟串口 ({VIRTUAL_PORT})")

print(f"\n数据流向: {ARDUINO_PORT} → {VIRTUAL_PORT} → 可视化EXE")
print("按 Ctrl+C 停止\n")

try:
    while True:
        if arduino.in_waiting:
            data = arduino.readline()
            virtual.write(data)
            # 可选：打印到控制台
            print(data.decode().strip())
except KeyboardInterrupt:
    print("\n\n停止转发")
finally:
    arduino.close()
    virtual.close()