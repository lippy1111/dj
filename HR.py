import serial
import pygame
import time
import threading
import random
import numpy as np

# ========== 配置 ==========
COM_PORT = 'COM5'           # Arduino端口
BAUD_RATE = 115200          # 波特率
BPM_UPDATE_INTERVAL = 10    # 每10秒更新一次BPM

# 五声音阶频率（do, re, mi, sol, la）
NOTES = {
    'do': 523.25,    # 261.63 × 2
    're': 587.33,    # 293.66 × 2
    'mi': 659.25,    # 329.63 × 2
    'sol': 783.99,   # 392.00 × 2
    'la': 880.00,    # 440.00 × 2
}

# 音符列表（用于随机选择）
NOTE_LIST = ['do', 're', 'mi', 'sol', 'la']
# ==========================

class HeartbeatMusic:
    def __init__(self):
        self.current_bpm = 70           # 当前使用的BPM（每10秒更新一次）
        self.target_bpm = 70            # 从Arduino读到的最新BPM
        self.last_bpm_update = 0        # 上次BPM更新时间
        self.last_play_time = 0
        self.running = True
        self.arduino = None
        
        # 初始化音频
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        
        # 预生成每个音符的声音
        self.sounds = {}
        for name, freq in NOTES.items():
            self.sounds[name] = self.generate_tone(freq, duration=0.3)
            print(f"✓ 生成音符 {name} ({freq} Hz)")
        
        # 连接Arduino
        try:
            self.arduino = serial.Serial(COM_PORT, BAUD_RATE, timeout=1)
            time.sleep(2)
            print(f"✓ 已连接到 {COM_PORT}")
        except Exception as e:
            print(f"✗ 无法连接 {COM_PORT}: {e}")
            exit(1)
        
        # 启动串口读取线程
        self.serial_thread = threading.Thread(target=self.read_serial, daemon=True)
        self.serial_thread.start()
        
        # 启动心跳播放线程
        self.play_thread = threading.Thread(target=self.play_heartbeat, daemon=True)
        self.play_thread.start()
        
        print(f"\n🎵 五声音阶心率音乐（随机模式）已启动")
        print(f"   可选音符: do, re, mi, sol, la")
        print(f"   每次随机选一个播放")
        print(f"   BPM更新间隔: {BPM_UPDATE_INTERVAL} 秒")
        print(f"   初始BPM: {self.current_bpm}")
        print(f"   播放间隔: {60/self.current_bpm:.1f} 秒")
        print("\n按 Ctrl+C 停止\n")
    
    def generate_tone(self, frequency, duration=0.3, sample_rate=44100):
        """生成指定频率和时长的正弦波声音（立体声）"""
        
        frames = int(duration * sample_rate)
        arr = np.arange(frames)
        
        # 生成单声道正弦波
        mono = np.sin(2 * np.pi * frequency * arr / sample_rate)
        
        # 添加渐入渐出
        fade_len = int(0.02 * sample_rate)
        if fade_len > 0:
            fade_in = np.linspace(0, 1, fade_len)
            fade_out = np.linspace(1, 0, fade_len)
            mono[:fade_len] *= fade_in
            mono[-fade_len:] *= fade_out
        
        # 转换为16位整数
        mono = (mono * 32767).astype(np.int16)
        
        # 转换为立体声
        stereo = np.column_stack((mono, mono))
        
        # 转换为pygame Sound对象
        sound = pygame.sndarray.make_sound(stereo)
        return sound
    
    def read_serial(self):
        """持续读取Arduino串口数据，更新target_bpm"""
        while self.running:
            try:
                if self.arduino and self.arduino.in_waiting:
                    line = self.arduino.readline().decode('utf-8', errors='ignore').strip()
                    
                    if line.startswith('B'):
                        try:
                            new_bpm = int(line[1:])
                            if 40 < new_bpm < 200:  # 合理的BPM范围
                                self.target_bpm = new_bpm
                                print(f"📊 读到BPM: {self.target_bpm} (等待更新)")
                        except:
                            pass
            except Exception as e:
                print(f"读取错误: {e}")
            
            time.sleep(0.01)
    
    def update_bpm_if_needed(self):
        """每10秒检查一次，更新当前使用的BPM"""
        current_time = time.time()
        
        if current_time - self.last_bpm_update >= BPM_UPDATE_INTERVAL:
            # 更新BPM
            old_bpm = self.current_bpm
            self.current_bpm = self.target_bpm
            self.last_bpm_update = current_time
            
            print(f"🔄 BPM已更新: {old_bpm} → {self.current_bpm} (间隔: {60/self.current_bpm:.1f}秒/拍)")
    
    def play_random_note(self):
        """随机播放一个五声音阶音符"""
        note_name = random.choice(NOTE_LIST)
        self.sounds[note_name].play()
        return note_name
    
    def play_heartbeat(self):
        """根据当前BPM节奏随机播放五声音阶音符"""
        beat_count = 0
        
        while self.running:
            # 检查是否需要更新BPM
            self.update_bpm_if_needed()
            
            current_time = time.time()
            
            # 计算播放间隔（秒）
            interval = 60.0 / self.current_bpm if self.current_bpm > 0 else 1.0
            
            # 按节奏播放
            if current_time - self.last_play_time >= interval:
                note = self.play_random_note()
                beat_count += 1
                self.last_play_time = current_time
                
                print(f"💓 心跳 #{beat_count} | 音符: {note} | 当前BPM: {self.current_bpm} | 间隔: {interval:.2f}秒")
            
            time.sleep(0.01)
    
    def stop(self):
        self.running = False
        if self.arduino:
            self.arduino.close()
        print("\n程序已停止")

if __name__ == "__main__":
    app = HeartbeatMusic()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        app.stop()