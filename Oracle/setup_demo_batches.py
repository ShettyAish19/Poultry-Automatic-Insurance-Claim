import os
import json
import requests
import time
from web3 import Web3
import re

# 1. Connect to Ganache
GANACHE_URL = "http://127.0.0.1:7545"
w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
if not w3.is_connected():
    print("Cannot connect to Ganache!")
    exit(1)

# 2. Extract Contract Address
with open(os.path.join("Oracle", "oracle.py"), "r", encoding="utf-8") as f:
    content = f.read()
match = re.search(r'CONTRACT_ADDRESS\s*=\s*w3\.to_checksum_address\(["\']([0-9a-fA-FcxX]+)["\']\)', content)
if match:
    CONTRACT_ADDRESS = w3.to_checksum_address(match.group(1))
else:
    print("Could not extract contract address!")
    exit(1)
print(f"Contract Address: {CONTRACT_ADDRESS}")

# 3. Load ABI
MINIMAL_ABI = [
    {
        "inputs": [
            {"internalType": "uint256", "name": "_batchID", "type": "uint256"},
            {"internalType": "address", "name": "_farmer", "type": "address"}
        ],
        "name": "registerBatch",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "inputs": [
            {"internalType": "uint256", "name": "", "type": "uint256"}
        ],
        "name": "batches",
        "outputs": [
            {"internalType": "uint256", "name": "batchID", "type": "uint256"},
            {"internalType": "address", "name": "currentOwner", "type": "address"},
            {"internalType": "uint256", "name": "ageWeeks", "type": "uint256"},
            {"internalType": "uint8", "name": "currentStage", "type": "uint8"},
            {"internalType": "uint8", "name": "healthStatus", "type": "uint8"},
            {"internalType": "bool", "name": "claimProcessed", "type": "bool"},
            {"internalType": "bool", "name": "exists", "type": "bool"},
            {"internalType": "string", "name": "ipfsCID", "type": "string"}
        ],
        "stateMutability": "view",
        "type": "function"
    }
]

contract = w3.eth.contract(address=CONTRACT_ADDRESS, abi=MINIMAL_ABI)

# Insurer account (Account 0) to register batches
insurer_private_key = "0x4f3edf983ac636a65a842ce7c78d9aa706d3b113bce9c46f30d7d21715b23b1d"
insurer_account = w3.eth.account.from_key(insurer_private_key)

farmer_address = "0x22d491Bde2303f2f43325b2108D26f1eAbA1e32b" # Farmer Arjun Nair

# Batches configuration
batch_configs = [
    {"id": 102, "age": 11, "status": 0, "status_lbl": "Healthy", "sensors": {"temp": 24.2, "hum": 53.5, "co2": 1400.0, "nh3": 8.5, "light": 15}},
    {"id": 103, "age": 10, "status": 1, "status_lbl": "Warning", "sensors": {"temp": 29.1, "hum": 63.8, "co2": 2450.0, "nh3": 19.8, "light": 15}},
    {"id": 104, "age": 9, "status": 2, "status_lbl": "Outbreak (0.05 ETH Payout)", "sensors": {"temp": 32.5, "hum": 69.5, "co2": 2900.0, "nh3": 25.5, "light": 15}},
    {"id": 105, "age": 8, "status": 2, "status_lbl": "Outbreak (0.01 ETH Payout)", "sensors": {"temp": 33.1, "hum": 72.0, "co2": 3100.0, "nh3": 26.8, "light": 15}},
]

# 4. Register Batches on-chain
for config in batch_configs:
    batch_id = config["id"]
    batch_info = contract.functions.batches(batch_id).call()
    if batch_info[6]: # exists field
        print(f"Batch {batch_id} already registered.")
    else:
        print(f"Registering Batch {batch_id}...")
        nonce = w3.eth.get_transaction_count(insurer_account.address)
        tx = contract.functions.registerBatch(batch_id, farmer_address).build_transaction({
            'from': insurer_account.address,
            'nonce': nonce,
            'gas': 200000,
            'gasPrice': w3.eth.gas_price if hasattr(w3.eth, 'gas_price') else w3.to_wei('1', 'gwei')
        })
        signed_tx = w3.eth.account.sign_transaction(tx, private_key=insurer_private_key)
        tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
        w3.eth.wait_for_transaction_receipt(tx_hash)
        print(f"Batch {batch_id} registered!")

# 5. Send Telemetry Updates to Flask Server
flask_url = "http://127.0.0.1:5000/update"
for config in batch_configs:
    payload = {
        "batchID": config["id"],
        "result": config["status"],
        "age": config["age"],
        **config["sensors"]
    }
    print(f"Sending telemetry for Batch {config['id']} (Age: {config['age']} wk, Status: {config['status_lbl']})...")
    try:
        res = requests.post(flask_url, json=payload)
        if res.status_code == 200:
            res_data = res.json()
            print(f"  - Success! Tx Hash: {res_data.get('tx_hash')}, IPFS CID: {res_data.get('ipfsCID')}")
        else:
            print(f"  - Failed! Response: {res.text}")
    except Exception as e:
        print(f"  - Error sending telemetry: {e}")

print("Batch setup complete!")
