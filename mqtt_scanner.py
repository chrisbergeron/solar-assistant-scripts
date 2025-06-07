#!/usr/bin/env python3
import os
import paho.mqtt.client as mqtt
from dotenv import load_dotenv

load_dotenv()

MQTT_HOST = os.getenv("MQTT_HOST", "192.168.0.191")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER")
MQTT_PASS = os.getenv("MQTT_PASS")
DEBUG = os.getenv("DEBUG", "true").lower() in ("1", "true", "yes")

def on_connect(client, userdata, flags, reasonCode, properties):
    if reasonCode == mqtt.MQTT_ERR_SUCCESS:
        print(f"✅ Connected to MQTT at {MQTT_HOST}:{MQTT_PORT}")
        client.subscribe("#")
    else:
        print(f"❌ MQTT connection failed with reason code {reasonCode}")

def on_message(client, userdata, msg):
    topic = msg.topic
    try:
        decoded = msg.payload.decode(errors="replace")
    except Exception as e:
        decoded = f"(decode error: {e})"
    print(f"📡 {topic} → {decoded}")

client = mqtt.Client(protocol=mqtt.MQTTv5)
client.username_pw_set(MQTT_USER, MQTT_PASS)
client.on_connect = on_connect
client.on_message = on_message

client.connect(MQTT_HOST, MQTT_PORT, 60)
client.loop_forever()