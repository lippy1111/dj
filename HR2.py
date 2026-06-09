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
BPM_STABILIZATION_TIME = 5  # 需要连续多少秒稳定BPM才能锁定
# ==========================

# 低音五声音阶频率（一个八度更低）
BASS_NOTES = {
    'do': 65.41,     # C2 (低音Do)
    're': 73.42,     # D2 (低音Re)
    'mi': 82.41,     # E2 (低音Mi)
    'sol': 98.00,    # G2 (低音Sol)
    'la': 110.00,    # A2 (低音La)
}

# 音符列表（用于随机选择）
NOTE_LIST = ['do', 're', 'mi', 'sol', 'la']

# 波形类型：'sine', 'square', 'sawtooth', 'triangle'
WAVE_TYPE = 'square'  # 方波听起来更厚实，像贝斯
# ==========================

class HeartbeatMusic:
    def __init__(self):
        self.current_bpm = 70           # 当前使用的BPM（每10秒更新一次）
        self.target_bpm = 70            # 从Arduino读到的最新BPM
        self.locked_bpm = None          # 锁定后的BPM值
        self.is_locked = False          # 是否已锁定
        self.last_bpm_update = 0        # 上次BPM更新时间
        self.last_play_time = 0
        self.running = True
        self.arduino = None
        
        # BPM稳定性检测
        self.bpm_readings = []           # 存储最近的BPM读数
        self.stable_start_time = None    # BPM开始稳定的时间
        
        # 下一个用户检测
        self.next_human_detected = False
        self.last_reset_time = 0
        
        # 初始化音频
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        
        # 预生成每个音符的贝斯声音
        self.sounds = {}
        for name, freq in BASS_NOTES.items():
            self.sounds[name] = self.generate_bass_tone(freq, duration=0.4, waveform=WAVE_TYPE)
            print(f"✓ 生成贝斯音符 {name} ({freq} Hz) - 波形: {WAVE_TYPE}")
        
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
        
        print(f"\n🎵 低音五声音阶心率音乐（锁定模式）已启动")
        print(f"   可选音符: do, re, mi, sol, la (低频范围: 65-110 Hz)")
        print(f"   波形类型: {WAVE_TYPE.upper()}")
        print(f"   锁定模式: 检测到稳定心跳后锁定BPM")
        print(f"   等待新的心跳输入...")
        print(f"   初始BPM: {self.current_bpm}")
        print(f"   播放间隔: {60/self.current_bpm:.1f} 秒")
        print("\n按 Ctrl+C 停止\n")
    
    def generate_bass_tone(self, frequency, duration=0.4, sample_rate=44100, waveform='square'):
        """生成贝斯风格的声音（更厚重，带谐波）"""
        frames = int(duration * sample_rate)
        arr = np.arange(frames)
        t = arr / sample_rate
        
        # 根据波形类型生成不同的音色
        if waveform == 'sine':
            wave = np.sin(2 * np.pi * frequency * t)
        elif waveform == 'square':
            wave = np.sign(np.sin(2 * np.pi * frequency * t))
            # 添加低通滤波效果（让方波更圆润）
            kernel_size = int(sample_rate / frequency / 20)
            if kernel_size > 1 and kernel_size % 2 == 0:
                kernel_size += 1
            if kernel_size > 1:
                kernel = np.ones(kernel_size) / kernel_size
                wave = np.convolve(wave, kernel, mode='same')
        elif waveform == 'sawtooth':
            wave = 2 * (frequency * t - np.floor(0.5 + frequency * t))
        elif waveform == 'triangle':
            wave = 2 * np.abs(2 * (frequency * t - np.floor(0.5 + frequency * t))) - 1
        else:
            wave = np.sin(2 * np.pi * frequency * t)
        
        # 添加低音增强
        wave = wave * 0.8
        sub_harmonic = 0.3 * np.sin(2 * np.pi * (frequency / 2) * t)
        wave = wave + sub_harmonic
        
        # 添加包络（Attack-Decay-Sustain-Release）
        attack = int(0.01 * sample_rate)
        decay = int(0.05 * sample_rate)
        sustain_level = 0.7
        release = int(0.1 * sample_rate)
        
        envelope = np.ones(frames)
        
        if attack > 0:
            envelope[:attack] = np.linspace(0, 1, attack)
        if decay > 0:
            envelope[attack:attack+decay] = np.linspace(1, sustain_level, decay)
        if release > 0 and frames > release:
            envelope[-release:] = np.linspace(sustain_level, 0, release)
        
        wave = wave * envelope
        
        fade_len = int(0.02 * sample_rate)
        if fade_len > 0 and fade_len < len(wave):
            fade_in = np.linspace(0, 1, fade_len)
            fade_out = np.linspace(1, 0, fade_len)
            wave[:fade_len] *= fade_in
            wave[-fade_len:] *= fade_out
        
        max_val = np.max(np.abs(wave))
        if max_val > 0:
            wave = wave / max_val * 0.9
        
        wave_int16 = (wave * 32767).astype(np.int16)
        stereo = np.column_stack((wave_int16, wave_int16))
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
                                
                                # 如果已锁定且检测到新用户
                                if self.is_locked:
                                    # 检测BPM的显著变化（表示新用户）
                                    if abs(new_bpm - self.locked_bpm) > 15:  # 变化超过15 BPM
                                        if not self.next_human_detected:
                                            self.next_human_detected = True
                                            print(f"\n🔄 检测到新的心跳模式 (BPM: {new_bpm})，准备切换...")
                                else:
                                    # 未锁定时，显示读取到的BPM
                                    print(f"📊 读到BPM: {self.target_bpm}")
                        except:
                            pass
                    elif line.startswith('RESET') or line.startswith('NEXT'):
                        # 可选：通过串口发送RESET或NEXT命令强制重置
                        self.reset_for_next_human()
                        print(f"🔄 收到重置命令，准备检测下一个人")
            except Exception as e:
                print(f"读取错误: {e}")
            
            time.sleep(0.01)
    
    def check_and_lock_bpm(self):
        """检查BPM是否稳定，如果稳定则锁定"""
        if self.is_locked:
            return
        
        current_time = time.time()
        
        # 将当前BPM添加到读数列表
        self.bpm_readings.append(self.target_bpm)
        
        # 只保留最近10个读数
        if len(self.bpm_readings) > 10:
            self.bpm_readings.pop(0)
        
        # 需要至少5个读数才能判断稳定性
        if len(self.bpm_readings) < 5:
            return
        
        # 计算读数的标准差（衡量稳定性）
        mean_bpm = np.mean(self.bpm_readings)
        std_bpm = np.std(self.bpm_readings)
        
        # 如果标准差小于3，说明BPM很稳定
        if std_bpm < 3:
            if self.stable_start_time is None:
                self.stable_start_time = current_time
                print(f"🔍 BPM开始稳定: {mean_bpm:.1f} ± {std_bpm:.1f}")
            elif current_time - self.stable_start_time >= BPM_STABILIZATION_TIME:
                # 锁定BPM
                self.locked_bpm = int(mean_bpm)
                self.current_bpm = self.locked_bpm
                self.is_locked = True
                self.last_bpm_update = current_time
                print(f"\n🔒 BPM已锁定！当前用户心率: {self.locked_bpm} BPM")
                print(f"   音乐将以恒定BPM播放，直到检测到下一个人\n")
        else:
            # BPM不稳定，重置稳定计时器
            self.stable_start_time = None
    
    def reset_for_next_human(self):
        """重置系统，准备检测下一个人"""
        self.is_locked = False
        self.locked_bpm = None
        self.next_human_detected = False
        self.bpm_readings = []
        self.stable_start_time = None
        self.target_bpm = 70  # 重置为默认值
        self.current_bpm = 70
        
        # 可选：播放一个提示音表示重置完成
        print(f"\n✅ 已重置，等待下一个人...")
        print(f"   当前BPM: {self.current_bpm}")
    
    def update_bpm_if_needed(self):
        """更新BPM逻辑（锁定模式）"""
        current_time = time.time()
        
        if not self.is_locked:
            # 未锁定时，尝试检测并锁定
            self.check_and_lock_bpm()
            
            # 每2秒显示等待状态
            if current_time - self.last_bpm_update >= 2:
                self.last_bpm_update = current_time
                print(f"⏳ 等待稳定心跳... 当前BPM: {self.target_bpm}")
        else:
            # 已锁定状态下，检查是否需要检测下一个人
            if self.next_human_detected:
                # 检测到下一个人后，重置系统
                self.reset_for_next_human()
                self.next_human_detected = False
    
    def play_random_note(self):
        """随机播放一个五声音阶贝斯音符"""
        note_name = random.choice(NOTE_LIST)
        self.sounds[note_name].play()
        return note_name
    
    def play_heartbeat(self):
        """根据当前BPM节奏随机播放贝斯音符"""
        beat_count = 0
        
        while self.running:
            # 更新BPM逻辑
            self.update_bpm_if_needed()
            
            current_time = time.time()
            
            # 计算播放间隔（秒）
            interval = 60.0 / self.current_bpm if self.current_bpm > 0 else 1.0
            
            # 按节奏播放
            if current_time - self.last_play_time >= interval:
                note = self.play_random_note()
                beat_count += 1
                self.last_play_time = current_time
                
                # 显示状态
                if self.is_locked:
                    status = "🔒 锁定"
                else:
                    status = "⏳ 检测中"
                
                beat_strength = "●" if beat_count % 4 == 0 else "○"
                print(f"{beat_strength} 心跳 #{beat_count} [{status}] | 贝斯: {note} | BPM: {self.current_bpm} | 间隔: {interval:.2f}秒")
            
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