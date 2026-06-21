import requests

# Your Laptop IP or localhost
url = "http://127.0.0.1:5000/update"

# Simulate an Outbreak detection (Result 2) with raw sensor readings
data = {
    "batchID": 103,
    "result": 2, 
    "age": 12,
    "temp": 32.5,
    "hum": 68.2,
    "co2": 2940.5,
    "nh3": 26.5,
    "light": 14
}

response = requests.post(url, json=data)
print(response.json())