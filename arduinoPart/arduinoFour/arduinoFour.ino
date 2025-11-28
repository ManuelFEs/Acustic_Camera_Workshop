const int micPin2 = A0;
const int micPin1 = A1;
const int micPin3 = A2;
const int micPin4 = A3;
const int sampleRate = 2000;   // Lower rate for 4 channels (2 kHz per channel)

void setup() {
  Serial.begin(250000);
}

void loop() {
  int sample1 = analogRead(micPin1);
  int sample2 = analogRead(micPin2);
  int sample3 = analogRead(micPin3);
  int sample4 = analogRead(micPin4);
  
  // Send Mic 1
  Serial.write((sample1 >> 8) & 0xFF);
  Serial.write(sample1 & 0xFF);
  
  // Send Mic 2
  Serial.write((sample2 >> 8) & 0xFF);
  Serial.write(sample2 & 0xFF);

  // Send Mic 3
  Serial.write((sample3 >> 8) & 0xFF);
  Serial.write(sample3 & 0xFF);

  // Send Mic 4
  Serial.write((sample4 >> 8) & 0xFF);
  Serial.write(sample4 & 0xFF);
  
  delayMicroseconds(1000000 / sampleRate);
}
