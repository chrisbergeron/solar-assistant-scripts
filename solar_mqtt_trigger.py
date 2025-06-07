#!/usr/bin/env python3
import subprocess
import paho.mqtt.client as mqtt
import os

# Get our env values
from dotenv import load_dotenv
load_dotenv()

# MQTT connection settings
MQTT_HOST = os.getenv("MQTT_HOST", "192.168.0.191")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER")
MQTT_PASS = os.getenv("MQTT_PASS")
MQTT_TOPICS = [
    ("solar/battery/soc", 0),
    ("solar/pv/power", 0)
]

# Trigger thresholds
SOC_THRESHOLD = 90
PV_POWER_THRESHOLD = 1000

# Runtime state
soc = 0
pv_power = 0

def run_automation():
    print("Conditions met: triggering automation...")
    subprocess.run(["curl", "-s", "http://192.168.0.123:8080/my-command"], check=False)

# UPDATED for MQTTv5 (no more warnings)
def on_connect(client, userdata, flags, reasonCode, properties):
    if reasonCode == mqtt.MQTT_ERR_SUCCESS:
        print("Connected to MQTT")
        for topic, qos in MQTT_TOPICS:
            client.subscribe(topic, qos)
    else:
        print(f"MQTT connection failed with reason code {reasonCode}")

def on_message(client, userdata, msg):
    global soc, pv_power
    topic = msg.topic
    try:
        payload = float(msg.payload.decode())
    except ValueError:
        print(f"Invalid payload: {msg.payload}")
        return

    if topic == "solar/battery/soc":
        soc = payload
    elif topic == "solar/pv/power":
        pv_power = payload

    print(f"🔋 SoC: {soc:.1f}% | ☀️ PV: {pv_power:.1f}W")

    if soc >= SOC_THRESHOLD and pv_power >= PV_POWER_THRESHOLD:
        run_automation()

# Use MQTTv5 to avoid deprecation warning
client = mqtt.Client(protocol=mqtt.MQTTv5, callback_api_version=5)
client.username_pw_set(MQTT_USER, MQTT_PASS)
client.on_connect = on_connect
client.on_message = on_message

client.connect(MQTT_HOST, MQTT_PORT, 60)
client.loop_forever()