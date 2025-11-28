const int micPin1 = A0;
const int sampleRate = 4000;   // 4 kHz per channel (approx)

void setup() {
  Serial.begin(250000);
}

void loop() {
  int sample1 = analogRead(micPin1);
  
  // Send Mic 1 (2 bytes)
  Serial.write((sample1 >> 8) & 0xFF);
  Serial.write(sample1 & 0xFF);
  
  delayMicroseconds(1000000 / sampleRate);
}
