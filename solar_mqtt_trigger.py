#!/usr/bin/env python3
import argparse
import paho.mqtt.client as mqtt
import os
import requests
import subprocess
import threading
import time
import yaml

from dotenv import load_dotenv

# Parse --config param if exists
parser = argparse.ArgumentParser(description="Solar MQTT Trigger")
parser.add_argument(
    "-c", "--config",
    help="Path to YAML config file",
    default="config.yml"
)
args = parser.parse_args()
config_file = args.config

# Load .env values
load_dotenv()

# Load YAML config
with open(config_file, "r") as f:
    config = yaml.safe_load(f)

# Extract config values
MQTT_HOST            = config["mqtt"].get("host") or os.getenv("MQTT_HOST", "localhost")
MQTT_PORT            = config["mqtt"].get("port") or int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER            = config["mqtt"].get("user") or os.getenv("MQTT_USER")
MQTT_PASS            = config["mqtt"].get("pass") or os.getenv("MQTT_PASS")
MQTT_TOPICS          = config["mqtt"]["topics"]
MQTT_HEARTBEAT_TOPIC = config["mqtt"].get("heartbeat_topic", "solar_assistant/monitor/heartbeat")
TRIGGER_COMMAND      = config.get("trigger_command")
ZIP_CODE             = config.get("zip_code", "32934")
TEMP_THRESHOLDS      = config.get("temperature", {})
TEMP_ABOVE           = TEMP_THRESHOLDS.get("above")
TEMP_BELOW           = TEMP_THRESHOLDS.get("below")
DEBUG                = os.getenv("DEBUG", "false").lower() in ("1", "true", "yes")

# Trigger thresholds
SOC_THRESHOLD      = config["thresholds"]["soc"]
PV_POWER_THRESHOLD = config["thresholds"]["pv_power"]
COOLDOWN_SECONDS   = config["thresholds"]["cooldown"]
TRIGGER_MODE       = config["thresholds"].get("trigger_mode", "above_threshold")
current_temp = None
last_temp_check = 0
TEMP_REFRESH_INTERVAL = 600  # 10 minutes

# Runtime state
soc = None
pv_power = None
last_trigger_time = 0  # Epoch timestamp of last automation trigger

# Run our automation after criteria is met
def run_automation():
    global last_trigger_time
    now = time.time()
    if now - last_trigger_time < COOLDOWN_SECONDS:
        if DEBUG:
            print(f"\n⏳ Cooldown active — skipping trigger. Next allowed in {int(COOLDOWN_SECONDS - (now - last_trigger_time))}s")
        return

    print("\nConditions met: triggering automation...")
    last_trigger_time = now

    if TRIGGER_COMMAND:
        subprocess.run(TRIGGER_COMMAND, shell=True, check=False)
    else:
        print("No trigger_command defined in config file.")

# Initial Mosquitto connection
def on_connect(client, userdata, flags, reasonCode, properties):
    if reasonCode == mqtt.MQTT_ERR_SUCCESS:
        print("Connected to MQTT")
        for topic, qos in MQTT_TOPICS:
            client.subscribe(topic, qos)
    else:
        print(f"MQTT connection failed with reason code {reasonCode}")

# Get temperature
# Will make this pull from Tempest and other sources as fallback.
def update_temperature():
    global current_temp, last_temp_check
    while True:
        success = False

        # 1️⃣ Primary: Open-Meteo (Celsius → Fahrenheit)
        try:
            geo = requests.get(
                f"https://geocoding-api.open-meteo.com/v1/search?postalcode={ZIP_CODE}&country=US",
                timeout=10
            ).json()
            coords = geo["results"][0]
            lat, lon = coords["latitude"], coords["longitude"]

            weather = requests.get(
                f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m",
                timeout=10
            ).json()
            celsius = weather["current"]["temperature_2m"]
            current_temp = round((celsius * 9 / 5) + 32, 1)
            last_temp_check = time.time()
            if DEBUG:
                print(f"[DEBUG] Temp from Open-Meteo: {celsius}°C ≈ {current_temp}°F")
            success = True
        except Exception as e:
            print(f"[WARN] Open-Meteo failed: {e}")

        # 2️⃣ Fallback: wttr.in (already Fahrenheit)
        if not success:
            try:
                print("zipcode: ",ZIP_CODE)
                resp = requests.get(f"https://wttr.in/{ZIP_CODE}?format=%t&u", timeout=10)
                if resp.status_code == 200:
                    raw = resp.text.strip().replace("°F", "").replace("+", "").replace("°", "")
                    current_temp = float(raw)
                    last_temp_check = time.time()
                    if DEBUG:
                        print(f"[DEBUG] Temp from wttr.in: {current_temp}°F")
            except Exception as e:
                print(f"[ERROR] wttr.in fallback failed: {e}")

        time.sleep(TEMP_REFRESH_INTERVAL)

# The actual automation logic
def conditions_met():
    if soc is None or pv_power is None or current_temp is None:
        if DEBUG:
            print("[DEBUG] Waiting for initial data: soc/pv_power/temp not ready.")
        return False

    if TEMP_ABOVE is not None and current_temp <= TEMP_ABOVE:
        if DEBUG:
            print(f"[DEBUG] Temp {current_temp}°F not above threshold {TEMP_ABOVE}")
        return False

    if TEMP_BELOW is not None and current_temp >= TEMP_BELOW:
        if DEBUG:
            print(f"[DEBUG] Temp {current_temp}°F not below threshold {TEMP_BELOW}")
        return False

    if DEBUG:
        print(f"[DEBUG] Temp = {current_temp}°F passed")

    if TRIGGER_MODE == "above_threshold":
        return soc >= SOC_THRESHOLD and pv_power >= PV_POWER_THRESHOLD
    elif TRIGGER_MODE == "below_threshold":
        return soc <= SOC_THRESHOLD and pv_power <= PV_POWER_THRESHOLD
    else:
        print(f"⚠️ Unknown trigger_mode: {TRIGGER_MODE}, defaulting to above_threshold")
        return soc >= SOC_THRESHOLD and pv_power >= PV_POWER_THRESHOLD

# When a MQTT message arrives, decode it
def on_message(client, userdata, msg):
    global soc, pv_power
    topic = msg.topic
    payload_str = msg.payload.decode()

    if DEBUG:
        print(f"[DEBUG] MQTT → {topic}: {payload_str}")
    #if DEBUG and (soc is not None and pv_power is not None):
    #    print(f"[DEBUG] All values ready — evaluating...")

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
        soc_str = f"{soc:.1f}" if soc is not None else "⏳"
        pv_str = f"{pv_power:.1f}" if pv_power is not None else "⏳"
        print(f"[DEBUG] SoC = {soc_str}, PV = {pv_str}, mode = {TRIGGER_MODE}")

    if conditions_met():
        run_automation()

# Post a pong into the MQTT topic, can probably remove this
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

# Start temperature thread
threading.Thread(target=update_temperature, daemon=True).start()

# Start heartbeat thread after client is defined
threading.Thread(target=mqtt_heartbeat, args=(client,), daemon=True).start()

# Start MQTT event loop
client.loop_forever()