#include <WiFi.h>
#include <WiFiClientSecure.h> 
#include <PubSubClient.h>

// --- Network Credentials ---
const char* ssid = "Farah";
const char* password = "12345678";
const char* mqtt_server = "b87bc43ddf5d40cd9f2433827e40623a.s1.eu.hivemq.cloud"; 
const int mqtt_port = 8883; 
const char* mqtt_user = "projectpi";
const char* mqtt_pass = "Projectpi123";

// --- Pin Definitions ---
#define MQ_PIN 5
#define PIR_PIN 48
#define BTN_PIN 39
#define BUZZER_PIN 40 
const int RED_LED = 21;    // Smoking Warning
const int GREEN_LED = 47;   // System Normal

WiFiClientSecure espClient; 
PubSubClient client(espClient);

// --- MQTT Callback (Listen for RPi commands) ---
void callback(char* topic, byte* payload, unsigned int length) {
  String message = "";
  for (int i = 0; i < length; i++) {
    message += (char)payload[i];
  }
  
  Serial.print("Command received [");
  Serial.print(topic);
  Serial.print("]: ");
  Serial.println(message);

  // Control LEDs based on Raspberry Pi Logic
  if (message == "smoke_warning") {
    digitalWrite(GREEN_LED, LOW);
    digitalWrite(RED_LED, HIGH); // Red ON for warning
  } 
  else if (message == "normal") {
    digitalWrite(GREEN_LED, HIGH); // Green ON for safe
    digitalWrite(RED_LED, LOW);
  }
}

void setup() {
  Serial.begin(115200);
  
  // Set Pin Modes
  pinMode(MQ_PIN, INPUT);
  pinMode(PIR_PIN, INPUT);
  pinMode(BTN_PIN, INPUT_PULLUP);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(RED_LED, OUTPUT);    
  pinMode(GREEN_LED, OUTPUT);  

  // Start with Green ON (System booting/Normal)
  digitalWrite(GREEN_LED, HIGH);
  digitalWrite(RED_LED, LOW);

  // WiFi Connection
  Serial.print("Connecting to WiFi...");
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) { 
    delay(500); 
    Serial.print("."); 
  }
  Serial.println("\nWiFi Connected.");

  // Security: Skip certificate validation for testing
  espClient.setInsecure(); 
  client.setServer(mqtt_server, mqtt_port);
  client.setCallback(callback); 
}

void reconnect() {
  while (!client.connected()) {
    Serial.print("Attempting MQTT connection...");
    String clientId = "BusStopNode-" + String(random(0xffff), HEX);

    if (client.connect(clientId.c_str(), mqtt_user, mqtt_pass)) {
      Serial.println("connected to Cloud!");
      // Subscribe to receive LED commands from RPi
      client.subscribe("busstop/control"); 
    } else {
      Serial.print("failed, rc=");
      Serial.print(client.state());
      delay(5000);
    }
  }
}

void loop() {
  if (!client.connected()) {
    reconnect();
  }
  client.loop();

  // Read Sensors
  int smoke = analogRead(MQ_PIN);
  int motion = digitalRead(PIR_PIN);
  bool emergency = (digitalRead(BTN_PIN) == LOW);

  // --- Professional Emergency Siren Logic ---
  if (emergency) {
    static unsigned long lastBuzzerToggle = 0;
    static bool buzzerState = false;

    // Pulse the buzzer every 150ms for a rapid "Emergency" sound
    if (millis() - lastBuzzerToggle > 150) {
      lastBuzzerToggle = millis();
      buzzerState = !buzzerState;
      digitalWrite(BUZZER_PIN, buzzerState ? HIGH : LOW);
    }
  } else {
    digitalWrite(BUZZER_PIN, LOW); // Silence buzzer if button not pressed
  }

  // Publish Sensor Data every 2 seconds
  static unsigned long lastTime = 0;
  if (millis() - lastTime > 2000) {
    lastTime = millis();
    
    // Format payload as JSON for the Raspberry Pi/Streamlit dashboard
    String payload = "{\"smoke\":" + String(smoke) + 
                     ",\"motion\":" + String(motion) + 
                     ",\"emergency\":" + String(emergency ? 1 : 0) + "}";
    
    client.publish("busstop/data", payload.c_str());
    Serial.print("Published to Cloud: "); Serial.println(payload);
  }
}