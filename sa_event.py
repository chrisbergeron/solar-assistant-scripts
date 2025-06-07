import paho.mqtt.client as mqtt

def on_message(client, userdata, msg):
    soc = float(msg.payload.decode())
    if soc > 90:
        print("🔥 High SoC! Triggering script...")
        import subprocess
        subprocess.run(["your-command.sh"])

client = mqtt.Client()
client.connect("solarassistant.local", 1883)
client.subscribe("solar/battery/soc")
client.on_message = on_message
client.loop_forever()