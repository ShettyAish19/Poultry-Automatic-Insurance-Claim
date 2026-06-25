import requests
import random
import sys

# Oracle Flask gateway URL
url = "http://127.0.0.1:5000/update"

print("=" * 50)
print(" Poultry IoT & TinyML Telemetry Simulator")
print("=" * 50)
print("Select the scenario to transmit to the dashboard:")
print("  [1] Healthy State  (Comfort zone, standard telemetry)")
print("  [2] Warning State  (Elevated gas/temp, system alert)")
print("  [3] Outbreak State (Critical levels, triggers auto-payout!)")
print("-" * 50)

choice = input("Enter choice (1-3) [Default: 1]: ").strip()
if not choice:
    choice = "1"

# Default batch settings
try:
    batch_id = input("Enter Batch ID [Default: 101]: ").strip()
    batch_id = int(batch_id) if batch_id else 101
    
    age = input("Enter Poultry Age in Weeks [Default: 12]: ").strip()
    age = int(age) if age else 12
except ValueError:
    print("[ERROR] Invalid inputs. Reverting to default Batch 101, Age 12.")
    batch_id = 101
    age = 12

# Generate realistic random data matching biological thresholds
if choice == "2":
    # Warning State
    result = 1
    temp = round(random.uniform(28.0, 30.5), 1)
    hum = round(random.uniform(61.0, 66.0), 1)
    co2 = round(random.uniform(2200.0, 2750.0), 1)
    nh3 = round(random.uniform(18.0, 21.5), 1)
    light = random.randint(10, 20)
    state_lbl = "Warning"
elif choice == "3":
    # Outbreak State
    result = 2
    temp = round(random.uniform(31.0, 34.5), 1)
    hum = round(random.uniform(67.0, 75.0), 1)
    co2 = round(random.uniform(2850.0, 3200.0), 1)
    nh3 = round(random.uniform(23.0, 28.0), 1)
    light = random.randint(10, 20)
    state_lbl = "Outbreak (Quarantine & Payout)"
else:
    # Healthy State
    result = 0
    temp = round(random.uniform(21.0, 26.5), 1)
    hum = round(random.uniform(50.0, 59.0), 1)
    co2 = round(random.uniform(1000.0, 1800.0), 1)
    nh3 = round(random.uniform(5.0, 14.5), 1)
    light = random.randint(10, 20)
    state_lbl = "Healthy"

data = {
    "batchID": batch_id,
    "result": result, 
    "age": age,
    "temp": temp,
    "hum": hum,
    "co2": co2,
    "nh3": nh3,
    "light": light
}

print("\nSimulating ESP32 Sensor Transmission...")
print(f"  - Batch ID: {batch_id}")
print(f"  - Batch Age: {age} weeks")
print(f"  - Sensor Readings:")
print(f"      * Temp: {temp} C (Threshold: <30.0 C)")
print(f"      * Hum:  {hum} %   (Threshold: <65.0 %)")
print(f"      * CO2:  {co2} ppm (Threshold: <2800 ppm)")
print(f"      * NH3:  {nh3} ppm (Threshold: <22.0 ppm)")
print(f"      * Light:{light} Lux")
print(f"  - TinyML Local Diagnosis: {state_lbl}")
print("-" * 50)

try:
    response = requests.post(url, json=data)
    if response.status_code == 200:
        res_json = response.json()
        print("\n[OK] Transmission Success!")
        print(f"  - Tx Hash:  {res_json.get('tx_hash')}")
        print(f"  - IPFS CID: {res_json.get('ipfsCID')}")
    else:
        print(f"\n[ERROR] Error from gateway: {response.text}")
except Exception as e:
    print(f"\n[ERROR] Connection failed: {e}")
    print("Ensure that you started the dashboard first, which runs the Flask server on port 5000!")
print("=" * 50)