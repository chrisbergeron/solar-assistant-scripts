import requests

def get_solarassistant_data():
    r = requests.get("http://solarassistant.local/api/system-overview.json")  # Replace with your IP or hostname
    return r.json()

data = get_solarassistant_data()
soc = data['battery']['soc']
solar_watts = data['pv']['power']

if soc > 90 and solar_watts > 1000:
    print("✅ Conditions met. Running automation...")
    # Run a shell command
    import subprocess
    subprocess.run(["curl", "-X", "GET", "http://192.168.0.123:8080/something"], check=True)
else:
    print("🔋 Waiting: SoC =", soc, "PV =", solar_watts)
  