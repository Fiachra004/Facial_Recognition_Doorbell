#include "Ultrasonic.h"

const int BUTTON_PIN = 9; // D8
const int BUZZER_PIN = 3; // D3
const int LIGHT_PIN = 8; // D8
const int LIGHT_SENSOR_PIN = A0; // A0
const int PIR_MOTION_SENSOR_PIN = 7; // D7
const int ULTRASONIC_RANGER_PIN = 6; // D6

const int DISTANCE_THRESHOLD = 300; // Centimetres, Safe max: 500
const int LIGHT_LEVEL_THRESHOLD = 50; // Values below are considered "dark"

const int SERIAL_BAUD_RATE = 9600; // Must be same on Raspberry Pi

Ultrasonic ultrasonic(ULTRASONIC_RANGER_PIN);

// Keep track of states and only send changes
int previousButtonState = LOW;
int previousMotionState = LOW;

// Automatic light when it is night time
bool nightLight = false;

void setup() {
  pinMode(BUTTON_PIN, INPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(LIGHT_PIN, OUTPUT);
  pinMode(LIGHT_SENSOR_PIN, INPUT);
  pinMode(PIR_MOTION_SENSOR_PIN, INPUT);

  Serial.begin(SERIAL_BAUD_RATE);
}

void loop() {
  const int currentButtonState = digitalRead(BUTTON_PIN);

  if (currentButtonState == LOW && previousButtonState == HIGH) {
    Serial.println("button:pressed");
    playDoorbell();
    previousButtonState = LOW;
  } else if (currentButtonState == HIGH && previousButtonState == LOW) {
    previousButtonState = HIGH;
  }

  const int currentPIRMotionState = digitalRead(PIR_MOTION_SENSOR_PIN);
  const int distance = ultrasonic.MeasureInCentimeters();

  if (currentPIRMotionState == HIGH && previousMotionState == LOW && distance <= DISTANCE_THRESHOLD) {
    Serial.println("motion:present");
    previousMotionState = HIGH;
  } else if (currentPIRMotionState == LOW && previousMotionState == HIGH && distance > DISTANCE_THRESHOLD ) {
    Serial.println("motion:none");
    previousMotionState = LOW;
  }

  const int lightLevel = analogRead(LIGHT_SENSOR_PIN);

  if (nightLight) {
    if (lightLevel < LIGHT_LEVEL_THRESHOLD) {
      digitalWrite(LIGHT_PIN, 1);
    } else {
      digitalWrite(LIGHT_PIN, 0);
    }
  } else {
    if (previousMotionState == HIGH && lightLevel < LIGHT_LEVEL_THRESHOLD) {
      digitalWrite(LIGHT_PIN, 1);
    } else {
      digitalWrite(LIGHT_PIN, 0);
    }
  }

  if (Serial.available() > 0) {
    String input = Serial.readStringUntil('\n');

    if (input.equals("night-light:on")) {
      nightLight = true;
    } else if (input.equals("night-light:off")) {
      nightLight = false;
    }
  }

  delay(10);
}

void playDoorbell() {
  analogWrite(BUZZER_PIN, 1);
  delay(500);
  analogWrite(BUZZER_PIN, 0);
}
