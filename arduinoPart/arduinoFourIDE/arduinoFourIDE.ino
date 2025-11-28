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
  
  Serial.print(sample1);
  Serial.print(" ");
  Serial.print(sample2);
  Serial.print(" ");
  Serial.print(sample3);
  Serial.print(" ");
  Serial.println(sample4);
  delay(10);
}
