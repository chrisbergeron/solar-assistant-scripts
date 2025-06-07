#!/usr/bin/env python3
import subprocess
import paho.mqtt.client as mqtt
import os
import threading
import time
from dotenv import load_dotenv
import yaml

# Load YAML config
with open("config.yaml", "r") as f:
    config = yaml.safe_load(f)

# Load .env values
load_dotenv()

DEBUG = os.getenv("DEBUG", "false").lower() in ("1", "true", "yes")

# Extract config values
MQTT_HOST = config["mqtt"]["host"]
MQTT_PORT = config["mqtt"]["port"]
MQTT_USER = config["mqtt"]["user"]
MQTT_PASS = config["mqtt"]["pass"]
MQTT_TOPICS = config["mqtt"]["topics"]
MQTT_HEARTBEAT_TOPIC = config["mqtt"].get("heartbeat_topic", "solar_assistant/monitor/heartbeat")

SOC_THRESHOLD = config["thresholds"]["soc"]
PV_POWER_THRESHOLD = config["thresholds"]["pv_power"]
COOLDOWN_SECONDS = config["thresholds"]["cooldown"]

# Runtime state
soc = 0
pv_power = 0

def run_automation():
    print("Conditions met: triggering automation...")
    subprocess.run(["curl", "-s", "http://192.168.0.123:8080/my-command"], check=False)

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
    payload_str = msg.payload.decode()

    if DEBUG:
        print(f"[DEBUG] MQTT → {topic}: {payload_str}")

    try:
        payload = float(payload_str)
    except ValueError:
        print(f"Invalid payload: {msg.payload}")
        return

    if topic == "solar_assistant/total/battery_state_of_charge/state":
        soc = payload
    elif topic == "solar_assistant/inverter_1/pv_power/state":
        pv_power = payload

    if DEBUG:
        print(f"[DEBUG] SoC = {soc:.1f}, PV = {pv_power:.1f}, thresholds = SoC>{SOC_THRESHOLD}, PV>{PV_POWER_THRESHOLD}")

    if soc >= SOC_THRESHOLD and pv_power >= PV_POWER_THRESHOLD:
        run_automation()

def mqtt_heartbeat(client):
    while True:
        timestamp = int(time.time())
        client.publish("solar_assistant/monitor/heartbeat", f"{timestamp}")
        if DEBUG:
            now = time.strftime("%Y-%m-%d %H:%M:%S")
            print(f"\rHeartbeat sent at {now}", end="", flush=True)
        time.sleep(60)

# Create client *before* starting heartbeat thread
client = mqtt.Client(protocol=mqtt.MQTTv5)
client.username_pw_set(MQTT_USER, MQTT_PASS)
client.on_connect = on_connect
client.on_message = on_message
client.connect(MQTT_HOST, MQTT_PORT, 60)

# Start heartbeat thread after client is defined
threading.Thread(target=mqtt_heartbeat, args=(client,), daemon=True).start()

# Start MQTT event loop
client.loop_forever()