// phaxi_led: the Arduino end of the phaxi protocol.
//
// Requires the ArduinoJson library (v7) from the Arduino Library Manager.
//
// Handles:
//   led    {"on": true|false}   turns the LED on pin 13 on or off
//   ping   {}                   replies with the uptime in milliseconds
// Sends every 5 seconds:
//   uptime {"ms": <millis>}     an event, no reply expected

#include <ArduinoJson.h>

const int LED_PIN = 13;
unsigned long lastUptime = 0;

void sendFrame(JsonDocument &doc) {
  serializeJson(doc, Serial);
  Serial.println();
}

void handleLine(const String &line) {
  JsonDocument in;
  if (deserializeJson(in, line)) {
    return;  // not JSON, ignore it
  }

  const char *topic = in["topic"] | "";
  bool isRequest = in["id"].is<int>();
  JsonDocument out;

  if (strcmp(topic, "led") == 0) {
    digitalWrite(LED_PIN, (in["data"]["on"] | false) ? HIGH : LOW);
    out["data"]["ok"] = true;
  } else if (strcmp(topic, "ping") == 0) {
    out["data"]["uptime"] = millis();
  } else {
    out["error"] = "unknown topic";
  }

  if (isRequest) {
    out["reply_to"] = in["id"];
    out["topic"] = topic;
    sendFrame(out);
  }
}

void setup() {
  Serial.begin(9600);
  pinMode(LED_PIN, OUTPUT);
}

void loop() {
  if (Serial.available()) {
    handleLine(Serial.readStringUntil('\n'));
  }

  if (millis() - lastUptime >= 5000) {
    lastUptime = millis();
    JsonDocument event;
    event["topic"] = "uptime";
    event["data"]["ms"] = millis();
    sendFrame(event);
  }
}
