import serial
import pygame
import time
import threading
import numpy as np

# ========== 配置 ==========
COM_PORT = 'COM5'           
BAUD_RATE = 115200          
TEST_DURATION = 20           # 测试时长（秒）
# ==========================

class HeartbeatMusic:
    def __init__(self):
        self.current_bpm = 70
        self.locked_bpm = None
        self.is_locked = False
        self.last_play_time = 0
        self.running = True
        self.arduino = None
        
        # 鼓声参数（可调节）
        self.drum_freq = 80        # 基础频率 (Hz)
        self.drum_volume = 0.95    # 音量 (0-1)
        self.drum_pitch = 1.0      # 音高倍数 (0.5-2.0)
        self.drum_decay = 12       # 衰减速度 (数字越大衰减越快)
        
        # 测试模式相关
        self.is_testing = False
        self.test_start_time = 0
        self.last_bpm_during_test = 70
        self.test_bpm_list = []
        
        # 初始化音频
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        
        # 生成初始鼓点声音
        self.update_drum_sound()
        print(f"✓ 鼓点声音已生成")
        
        # 连接Arduino
        try:
            self.arduino = serial.Serial(COM_PORT, BAUD_RATE, timeout=1)
            time.sleep(2)
            print(f"✓ 已连接到 {COM_PORT}")
        except Exception as e:
            print(f"✗ 无法连接 {COM_PORT}: {e}")
            exit(1)
        
        # 启动线程
        self.serial_thread = threading.Thread(target=self.read_serial, daemon=True)
        self.serial_thread.start()
        
        self.play_thread = threading.Thread(target=self.play_heartbeat, daemon=True)
        self.play_thread.start()
        
        print(f"\n{'='*50}")
        print(f"🥁 心率鼓机（可调节鼓声）")
        print(f"{'='*50}")
        print(f"   测试时长: {TEST_DURATION} 秒")
        print(f"\n操作说明:")
        print(f"   【R】开始20秒测试 / 切换下一个人")
        print(f"   【↑】 增加音量")
        print(f"   【↓】 减小音量")
        print(f"   【→】 提高音高（频率变高）")
        print(f"   【←】 降低音高（频率变低）")
        print(f"   【+】 让鼓声更低沉（降低基础频率）")
        print(f"   【-】 让鼓声更尖锐（提高基础频率）")
        print(f"   【Ctrl+C】退出程序")
        print(f"\n💡 提示: 按 R 键开始测试")
        print(f"{'='*50}\n")
        
        # 显示当前鼓声参数
        self.show_drum_settings()
    
    def generate_drum_sound(self):
        """根据当前参数生成鼓点声音"""
        duration = 0.15
        sample_rate = 44100
        frames = int(duration * sample_rate)
        t = np.arange(frames) / sample_rate
        
        # 应用音高倍数
        actual_freq = self.drum_freq * self.drum_pitch
        
        # 主频率（低频冲击）
        drum = np.sin(2 * np.pi * actual_freq * t)
        
        # 添加高频冲击（也受音高影响）
        attack_freq = 400 * self.drum_pitch
        attack = np.sin(2 * np.pi * attack_freq * t) * np.exp(-t * 20)
        
        # 组合
        wave = drum * np.exp(-t * self.drum_decay) + attack * 0.3
        
        # 包络
        envelope = np.exp(-t * self.drum_decay)
        wave = wave * envelope
        
        # 应用音量
        max_val = np.max(np.abs(wave))
        if max_val > 0:
            wave = wave / max_val * self.drum_volume
        
        # 转换为16位整数
        wave_int16 = (wave * 32767).astype(np.int16)
        
        # 转换为立体声
        stereo = np.column_stack((wave_int16, wave_int16))
        
        # 转换为pygame Sound对象
        sound = pygame.sndarray.make_sound(stereo)
        return sound
    
    def update_drum_sound(self):
        """重新生成鼓声（参数改变后调用）"""
        self.drum_sound = self.generate_drum_sound()
    
    def show_drum_settings(self):
        """显示当前鼓声参数"""
        actual_freq = self.drum_freq * self.drum_pitch
        print(f"\n{'='*40}")
        print(f"🥁 当前鼓声设置:")
        print(f"   音量: {int(self.drum_volume * 100)}%")
        print(f"   基础频率: {self.drum_freq} Hz")
        print(f"   音高倍数: {self.drum_pitch:.2f}x")
        print(f"   实际频率: {actual_freq:.1f} Hz")
        print(f"   衰减速度: {self.drum_decay}")
        print(f"{'='*40}\n")
    
    def adjust_volume(self, delta):
        """调整音量"""
        new_volume = self.drum_volume + delta
        if 0.1 <= new_volume <= 1.0:
            self.drum_volume = new_volume
            self.update_drum_sound()
            print(f"🔊 音量: {int(self.drum_volume * 100)}%")
        elif new_volume < 0.1:
            print(f"🔇 已经是最小音量")
        else:
            print(f"🔊 已经是最大音量")
    
    def adjust_pitch(self, delta):
        """调整音高倍数"""
        new_pitch = self.drum_pitch + delta
        if 0.5 <= new_pitch <= 2.0:
            self.drum_pitch = new_pitch
            self.update_drum_sound()
            actual_freq = self.drum_freq * self.drum_pitch
            print(f"🎵 音高: {self.drum_pitch:.2f}x (实际频率: {actual_freq:.1f} Hz)")
        elif new_pitch < 0.5:
            print(f"🎵 已经是最低音高")
        else:
            print(f"🎵 已经是最高音高")
    
    def adjust_base_freq(self, delta):
        """调整基础频率"""
        new_freq = self.drum_freq + delta
        if 40 <= new_freq <= 200:
            self.drum_freq = new_freq
            self.update_drum_sound()
            actual_freq = self.drum_freq * self.drum_pitch
            print(f"🎵 基础频率: {self.drum_freq} Hz (实际: {actual_freq:.1f} Hz)")
        elif new_freq < 40:
            print(f"🎵 已经是最低频率")
        else:
            print(f"🎵 已经是最高频率")
    
    def read_serial(self):
        """读取串口数据"""
        while self.running:
            try:
                if self.arduino and self.arduino.in_waiting:
                    line = self.arduino.readline().decode('utf-8', errors='ignore').strip()
                    
                    try:
                        if line.startswith('B'):
                            bpm = int(line[1:])
                        else:
                            bpm = int(line)
                        
                        if self.is_testing:
                            self.last_bpm_during_test = bpm
                            self.test_bpm_list.append(bpm)
                            elapsed = time.time() - self.test_start_time
                            remaining = TEST_DURATION - elapsed
                            print(f"📊 [{elapsed:.1f}s | 剩余 {remaining:.1f}s] BPM: {bpm}")
                        
                    except ValueError:
                        pass
                        
            except Exception as e:
                pass
            
            time.sleep(0.05)
    
    def start_test(self):
        """开始20秒测试"""
        if self.is_testing:
            print("⚠️  测试已在进行中，请等待20秒结束")
            return
        
        self.is_locked = False
        self.is_testing = True
        self.test_start_time = time.time()
        self.last_bpm_during_test = 70
        self.test_bpm_list = []
        
        print(f"\n{'='*50}")
        print(f"🔵 开始20秒测试！请保持手指不动...")
        print(f"   将显示每秒读到的BPM")
        print(f"   20秒后锁定最后收到的BPM")
        print(f"{'='*50}\n")
        
        self.test_timer = threading.Timer(TEST_DURATION, self.end_test)
        self.test_timer.start()
    
    def end_test(self):
        """结束测试，锁定最后收到的BPM"""
        self.is_testing = False
        
        final_bpm = self.last_bpm_during_test
        
        print(f"\n{'='*50}")
        print(f"🔵 测试结束")
        print(f"   共收到 {len(self.test_bpm_list)} 个BPM数据")
        if len(self.test_bpm_list) > 0:
            print(f"   BPM范围: {min(self.test_bpm_list)} - {max(self.test_bpm_list)}")
        print(f"   最后收到的BPM: {final_bpm}")
        
        self.locked_bpm = final_bpm
        self.current_bpm = self.locked_bpm
        self.is_locked = True
        self.last_play_time = time.time()
        
        print(f"\n🔒 心率已锁定！")
        print(f"   当前心率: {self.locked_bpm} BPM")
        print(f"   鼓点节奏: {60/self.locked_bpm:.1f} 秒/拍")
        print(f"   按 R 键重新测试（下一个人）")
        print(f"{'='*50}\n")
    
    def reset_for_next_person(self):
        """重置，准备下一个人"""
        if hasattr(self, 'test_timer') and self.test_timer and self.test_timer.is_alive():
            self.test_timer.cancel()
        
        self.is_locked = False
        self.is_testing = False
        self.locked_bpm = None
        self.current_bpm = 70
        self.last_bpm_during_test = 70
        self.test_bpm_list = []
        self.last_play_time = time.time()
        
        print(f"\n{'='*50}")
        print(f"✅ 已重置，准备检测下一个人")
        print(f"   按 R 键开始20秒测试")
        print(f"{'='*50}\n")
    
    def play_heartbeat(self):
        """播放心跳鼓点"""
        beat_count = 0
        
        while self.running:
            current_time = time.time()
            
            if self.is_locked:
                interval = 60.0 / self.current_bpm if self.current_bpm > 0 else 1.0
                
                if current_time - self.last_play_time >= interval:
                    self.drum_sound.play()
                    beat_count += 1
                    self.last_play_time = current_time
                    
                    if beat_count % 4 == 0:
                        print(f"🥁 咚！ #{beat_count} | {self.current_bpm} BPM")
                    else:
                        print(f"🥁 哒  #{beat_count} | {self.current_bpm} BPM")
            
            time.sleep(0.01)
    
    def check_keys(self):
        """监听所有按键"""
        try:
            import msvcrt
            while self.running:
                try:
                    if msvcrt.kbhit():
                        key = msvcrt.getch()
                        
                        # R键 - 测试
                        if key == b'r' or key == b'R':
                            if self.is_testing:
                                print(f"\n⚠️  测试中，请等待{TEST_DURATION}秒结束")
                            else:
                                self.reset_for_next_person()
                                time.sleep(0.3)
                                self.start_test()
                            time.sleep(0.3)
                        
                        # 方向键（特殊处理）
                        elif key == b'\xe0':  # 方向键前缀
                            key2 = msvcrt.getch()
                            if key2 == b'H':  # 上箭头 - 音量+
                                self.adjust_volume(0.05)
                            elif key2 == b'P':  # 下箭头 - 音量-
                                self.adjust_volume(-0.05)
                            elif key2 == b'M':  # 右箭头 - 音高+
                                self.adjust_pitch(0.05)
                            elif key2 == b'K':  # 左箭头 - 音高-
                                self.adjust_pitch(-0.05)
                        
                        # +/- 键调整基础频率
                        elif key == b'+' or key == b'=':
                            self.adjust_base_freq(5)
                        elif key == b'-' or key == b'_':
                            self.adjust_base_freq(-5)
                        
                        # 可选：数字键快速调节
                        elif key == b'1':
                            self.drum_volume = 0.3
                            self.update_drum_sound()
                            print(f"🔊 音量: 30%")
                        elif key == b'2':
                            self.drum_volume = 0.5
                            self.update_drum_sound()
                            print(f"🔊 音量: 50%")
                        elif key == b'3':
                            self.drum_volume = 0.7
                            self.update_drum_sound()
                            print(f"🔊 音量: 70%")
                        elif key == b'4':
                            self.drum_volume = 0.9
                            self.update_drum_sound()
                            print(f"🔊 音量: 90%")
                        elif key == b'5':
                            self.drum_volume = 1.0
                            self.update_drum_sound()
                            print(f"🔊 音量: 100%")
                        
                        # S键 - 显示当前设置
                        elif key == b's' or key == b'S':
                            self.show_drum_settings()
                            
                except:
                    pass
                time.sleep(0.05)
        except:
            # 非Windows系统
            print("提示: 非Windows系统，键盘调节功能受限")
            while self.running:
                cmd = input()
                if cmd.lower() == 'r':
                    if self.is_testing:
                        print(f"⚠️  测试中，请稍后...")
                    else:
                        self.reset_for_next_person()
                        self.start_test()
                elif cmd == 'up':
                    self.adjust_volume(0.05)
                elif cmd == 'down':
                    self.adjust_volume(-0.05)
                elif cmd == 'right':
                    self.adjust_pitch(0.05)
                elif cmd == 'left':
                    self.adjust_pitch(-0.05)
    
    def stop(self):
        self.running = False
        if hasattr(self, 'test_timer') and self.test_timer:
            try:
                self.test_timer.cancel()
            except:
                pass
        if self.arduino:
            self.arduino.close()
        print("\n程序已停止")

if __name__ == "__main__":
    app = HeartbeatMusic()
    
    # 启动键盘监听线程
    key_thread = threading.Thread(target=app.check_keys, daemon=True)
    key_thread.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        app.stop()