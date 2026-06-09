/*
 * DUAL PPG SENSOR - Based on merchant's original working code
 * Uses the exact same algorithm that worked in their EXE
 */

const int pulsePin1 = A0;
const int pulsePin2 = A1;
const int blinkPin = 13;

// Participant 1 - Same variables as original
volatile int Signal1;
volatile unsigned long sampleCounter1 = 0;
volatile unsigned long lastBeatTime1 = 0;
volatile int P1 = 512;
volatile int T1 = 512;
volatile int thresh1 = 512;
volatile int amp1 = 100;
volatile boolean firstBeat1 = true;
volatile boolean secondBeat1 = false;
volatile boolean Pulse1 = false;
volatile int IBI1 = 600;
volatile int BPM1 = 70;
volatile int rate1[10];
volatile unsigned long lastBeatCheck1 = 0;

// Participant 2 - Same variables as original
volatile int Signal2;
volatile unsigned long sampleCounter2 = 0;
volatile unsigned long lastBeatTime2 = 0;
volatile int P2 = 512;
volatile int T2 = 512;
volatile int thresh2 = 512;
volatile int amp2 = 100;
volatile boolean firstBeat2 = true;
volatile boolean secondBeat2 = false;
volatile boolean Pulse2 = false;
volatile int IBI2 = 600;
volatile int BPM2 = 70;
volatile int rate2[10];
volatile unsigned long lastBeatCheck2 = 0;

unsigned long lastSendTime = 0;

void setup() {
  Serial.begin(115200);
  
  // Initialize rate arrays
  for(int i = 0; i < 10; i++) {
    rate1[i] = 600;
    rate2[i] = 600;
  }
  
  pinMode(blinkPin, OUTPUT);
  interruptSetup();
  
  Serial.println("DUAL PPG READY");
}

void interruptSetup() {
  TCCR2A = 0x02;
  TCCR2B = 0x06;
  OCR2A = 0x7C;
  TIMSK2 = 0x02;
  sei();
}

ISR(TIMER2_COMPA_vect) {
  cli();
  
  // Read BOTH sensors exactly like original reads one
  Signal1 = analogRead(pulsePin1);
  Signal2 = analogRead(pulsePin2);
  
  // Process Participant 1 (IDENTICAL to original algorithm)
  sampleCounter1 += 2;
  int N1 = sampleCounter1 - lastBeatTime1;
  
  // Find peak and trough
  if(Signal1 < thresh1 && N1 > (IBI1/5)*3) {
    if(Signal1 < T1) {
      T1 = Signal1;
    }
  }
  
  if(Signal1 > thresh1 && Signal1 > P1) {
    P1 = Signal1;
  }
  
  // Look for heartbeat
  if(N1 > 250) {
    if((Signal1 > thresh1) && (Pulse1 == false) && (N1 > (IBI1/5)*3)) {
      Pulse1 = true;
      digitalWrite(blinkPin, HIGH);
      IBI1 = sampleCounter1 - lastBeatTime1;
      lastBeatTime1 = sampleCounter1;
      
      if(secondBeat1) {
        secondBeat1 = false;
        for(int i = 0; i <= 9; i++) {
          rate1[i] = IBI1;
        }
      }
      
      if(firstBeat1) {
        firstBeat1 = false;
        secondBeat1 = true;
        sei();
        return;
      }
      
      // Calculate BPM from last 10 beats
      word runningTotal1 = 0;
      for(int i = 0; i <= 8; i++) {
        rate1[i] = rate1[i+1];
        runningTotal1 += rate1[i];
      }
      rate1[9] = IBI1;
      runningTotal1 += rate1[9];
      runningTotal1 /= 10;
      BPM1 = 60000 / runningTotal1;
    }
  }
  
  if(Signal1 < thresh1 && Pulse1 == true) {
    digitalWrite(blinkPin, LOW);
    Pulse1 = false;
    amp1 = P1 - T1;
    thresh1 = amp1/2 + T1;
    P1 = thresh1;
    T1 = thresh1;
  }
  
  if(N1 > 2500) {
    thresh1 = 512;
    P1 = 512;
    T1 = 512;
    lastBeatTime1 = sampleCounter1;
    firstBeat1 = true;
    secondBeat1 = false;
  }
  
  // Process Participant 2 (IDENTICAL algorithm)
  sampleCounter2 += 2;
  int N2 = sampleCounter2 - lastBeatTime2;
  
  if(Signal2 < thresh2 && N2 > (IBI2/5)*3) {
    if(Signal2 < T2) {
      T2 = Signal2;
    }
  }
  
  if(Signal2 > thresh2 && Signal2 > P2) {
    P2 = Signal2;
  }
  
  if(N2 > 250) {
    if((Signal2 > thresh2) && (Pulse2 == false) && (N2 > (IBI2/5)*3)) {
      Pulse2 = true;
      IBI2 = sampleCounter2 - lastBeatTime2;
      lastBeatTime2 = sampleCounter2;
      
      if(secondBeat2) {
        secondBeat2 = false;
        for(int i = 0; i <= 9; i++) {
          rate2[i] = IBI2;
        }
      }
      
      if(firstBeat2) {
        firstBeat2 = false;
        secondBeat2 = true;
        sei();
        return;
      }
      
      word runningTotal2 = 0;
      for(int i = 0; i <= 8; i++) {
        rate2[i] = rate2[i+1];
        runningTotal2 += rate2[i];
      }
      rate2[9] = IBI2;
      runningTotal2 += rate2[9];
      runningTotal2 /= 10;
      BPM2 = 60000 / runningTotal2;
    }
  }
  
  if(Signal2 < thresh2 && Pulse2 == true) {
    Pulse2 = false;
    amp2 = P2 - T2;
    thresh2 = amp2/2 + T2;
    P2 = thresh2;
    T2 = thresh2;
  }
  
  if(N2 > 2500) {
    thresh2 = 512;
    P2 = 512;
    T2 = 512;
    lastBeatTime2 = sampleCounter2;
    firstBeat2 = true;
    secondBeat2 = false;
  }
  
  sei();
}

void loop() {
  unsigned long now = millis();
  
  // Send BPM every second (same as original frequency)
  if(now - lastSendTime >= 1000) {
    if(BPM1 >= 40 && BPM1 <= 200) {
      Serial.print("A0:");
      Serial.println(BPM1);
    }
    
    if(BPM2 >= 40 && BPM2 <= 200) {
      Serial.print("A1:");
      Serial.println(BPM2);
    }
    
    lastSendTime = now;
  }
  
  delay(5);
}