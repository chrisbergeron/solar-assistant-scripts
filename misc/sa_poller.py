#!/usr/bin/env python3
import requests
import subprocess
import time

SOLAR_ASSISTANT_URL = "http://192.168.0.191/api/system-overview.json"

SOC_THRESHOLD = 90        # percent
PV_POWER_THRESHOLD = 1000 # watts
CHECK_INTERVAL = 60       # seconds

def get_system_data():
    try:
        r = requests.get(SOLAR_ASSISTANT_URL, timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"⚠️ Error fetching data: {e}")
        return None

def run_automation():
    print("✅ Conditions met. Running automation...")
    subprocess.run(["echo", "curl", "-s", "http://192.168.0.123:8080/my-command"], check=False)

if __name__ == "__main__":
    while True:
        data = get_system_data()
        if data:
            soc = data.get("battery", {}).get("soc", 0)
            pv_power = data.get("pv", {}).get("power", 0)
            print(f"🔋 SoC: {soc}% | ☀️ PV Power: {pv_power}W")

            if soc >= SOC_THRESHOLD and pv_power >= PV_POWER_THRESHOLD:
                run_automation()
        time.sleep(CHECK_INTERVAL)