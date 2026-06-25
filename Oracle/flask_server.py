from web3 import Web3
from flask import Flask, request, jsonify
import json
import os
import hashlib
import time
import requests

# --- 1. BLOCKCHAIN CONFIGURATION ---
GANACHE_URL = "http://127.0.0.1:7545" 
w3 = Web3(Web3.HTTPProvider(GANACHE_URL))

if w3.is_connected():
    print("[OK] Python is successfully connected to Ganache!")
else:
    print("[ERROR] Python CANNOT connect to Ganache. Check port 7545!")

# --- MANDATORY CONFIGURATION ---
PRIVATE_KEY_INPUT = "0x6cbed15c793ce57650b9877cf6fa156fbef513c4e6134f022a85b1ffdd59b2a1"

oracle_account = w3.eth.account.from_key(PRIVATE_KEY_INPUT)
ORACLE_ADDRESS = oracle_account.address
ORACLE_PRIVATE_KEY = PRIVATE_KEY_INPUT

CONTRACT_ADDRESS = w3.to_checksum_address("0xe78A0F7E598Cc8b0Bb87894B0F60dD2a88d6a8Ab")

CONTRACT_ABI = json.loads('''[
	{
		"inputs": [
			{
				"internalType": "address",
				"name": "_aiOracle",
				"type": "address"
			}
		],
		"stateMutability": "payable",
		"type": "constructor"
	},
	{
		"anonymous": false,
		"inputs": [
			{
				"indexed": false,
				"internalType": "uint256",
				"name": "batchID",
				"type": "uint256"
			},
			{
				"indexed": false,
				"internalType": "uint8",
				"name": "status",
				"type": "uint8"
			}
		],
		"name": "HealthAlert",
		"type": "event"
	},
	{
		"anonymous": false,
		"inputs": [
			{
				"indexed": false,
				"internalType": "uint256",
				"name": "batchID",
				"type": "uint256"
			},
			{
				"indexed": false,
				"internalType": "address",
				"name": "farmer",
				"type": "address"
			},
			{
				"indexed": false,
				"internalType": "uint256",
				"name": "amount",
				"type": "uint256"
			}
		],
		"name": "Payout",
		"type": "event"
	},
	{
		"inputs": [
			{
				"internalType": "uint256",
				"name": "_batchID",
				"type": "uint256"
			},
			{
				"internalType": "address",
				"name": "_farmer",
				"type": "address"
			}
		],
		"name": "registerBatch",
		"outputs": [],
		"stateMutability": "nonpayable",
		"type": "function"
	},
	{
		"inputs": [
			{
				"internalType": "uint256",
				"name": "_batchID",
				"type": "uint256"
			},
			{
				"internalType": "address",
				"name": "_newOwner",
				"type": "address"
			},
			{
				"internalType": "enum PoultrySupplyChain.Stage",
				"name": "_nextStage",
				"type": "uint8"
			}
		],
		"name": "transferBatch",
		"outputs": [],
		"stateMutability": "nonpayable",
		"type": "function"
	},
	{
		"anonymous": false,
		"inputs": [
			{
				"indexed": false,
				"internalType": "uint256",
				"name": "batchID",
				"type": "uint256"
			},
			{
				"indexed": false,
				"internalType": "address",
				"name": "from",
				"type": "address"
			},
			{
				"indexed": false,
				"internalType": "address",
				"name": "to",
				"type": "address"
			},
			{
				"indexed": false,
				"internalType": "enum PoultrySupplyChain.Stage",
				"name": "stage",
				"type": "uint8"
			}
		],
		"name": "Transfered",
		"type": "event"
	},
	{
		"inputs": [
			{
				"internalType": "uint256",
				"name": "_batchID",
				"type": "uint256"
			},
			{
				"internalType": "uint8",
				"name": "_aiResult",
				"type": "uint8"
			},
			{
				"internalType": "uint256",
				"name": "_age",
				"type": "uint256"
			},
			{
				"internalType": "string",
				"name": "_ipfsCID",
				"type": "string"
			}
		],
		"name": "updateHealth",
		"outputs": [],
		"stateMutability": "nonpayable",
		"type": "function"
	},
	{
		"inputs": [],
		"name": "withdrawExcess",
		"outputs": [],
		"stateMutability": "nonpayable",
		"type": "function"
	},
	{
		"stateMutability": "payable",
		"type": "receive"
	},
	{
		"inputs": [],
		"name": "aiOracle",
		"outputs": [
			{
				"internalType": "address",
				"name": "",
				"type": "address"
			}
		],
		"stateMutability": "view",
		"type": "function"
	},
	{
		"inputs": [
			{
				"internalType": "uint256",
				"name": "",
				"type": "uint256"
			}
		],
		"name": "batches",
		"outputs": [
			{
				"internalType": "uint256",
				"name": "batchID",
				"type": "uint256"
			},
			{
				"internalType": "address",
				"name": "currentOwner",
				"type": "address"
			},
			{
				"internalType": "uint256",
				"name": "ageWeeks",
				"type": "uint256"
			},
			{
				"internalType": "enum PoultrySupplyChain.Stage",
				"name": "currentStage",
				"type": "uint8"
			},
			{
				"internalType": "uint8",
				"name": "healthStatus",
				"type": "uint8"
			},
			{
				"internalType": "bool",
				"name": "claimProcessed",
				"type": "bool"
			},
			{
				"internalType": "bool",
				"name": "exists",
				"type": "bool"
			},
			{
				"internalType": "string",
				"name": "ipfsCID",
				"type": "string"
			}
		],
		"stateMutability": "view",
		"type": "function"
	},
	{
		"inputs": [],
		"name": "insurer",
		"outputs": [
			{
				"internalType": "address",
				"name": "",
				"type": "address"
			}
		],
		"stateMutability": "view",
		"type": "function"
	}
]''')

contract = w3.eth.contract(address=CONTRACT_ADDRESS, abi=CONTRACT_ABI)

# --- 2. FLASK SERVER (API for ESP32) ---
app = Flask(__name__)

# Load environment variables
def load_dotenv():
    for path in [".env", "../.env"]:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    if "=" in line and not line.startswith("#"):
                        k, v = line.strip().split("=", 1)
                        os.environ[k.strip()] = v.strip().strip('"').strip("'")

load_dotenv()
PINATA_API_KEY = os.getenv("PINATA_API_KEY", "your_pinata_api_key")
PINATA_SECRET_KEY = os.getenv("PINATA_SECRET_KEY", "your_pinata_secret_key")

def upload_to_ipfs(batch_id, telemetry_data):
    """Uploads telemetry logs to IPFS via Pinata, fallback to local storage if API keys not set."""
    if PINATA_API_KEY != "your_pinata_api_key" and PINATA_SECRET_KEY != "your_pinata_secret_key":
        url = "https://api.pinata.cloud/pinning/pinJSONToIPFS"
        headers = {
            "pinata_api_key": PINATA_API_KEY,
            "pinata_secret_api_key": PINATA_SECRET_KEY,
            "Content-Type": "application/json"
        }
        payload = {
            "pinataContent": {
                "batchID": batch_id,
                "timestamp": int(time.time()),
                "telemetry": telemetry_data
            },
            "pinataMetadata": {
                "name": f"batch_{batch_id}_log.json"
            }
        }
        try:
            response = requests.post(url, json=payload, headers=headers)
            if response.status_code == 200:
                cid = response.json()["IpfsHash"]
                print(f"[OK] Real IPFS Upload success. CID: {cid}")
                return cid
        except Exception as e:
            print(f"[WARN] Real IPFS Upload failed (falling back to mock): {e}")

    # Fallback to local mock storage
    serialized = json.dumps(telemetry_data, sort_keys=True)
    content_hash = hashlib.sha256(serialized.encode('utf-8')).hexdigest()[:32]
    mock_cid = f"QmMock{content_hash}"
    
    os.makedirs("mock_ipfs_storage", exist_ok=True)
    local_path = os.path.join("mock_ipfs_storage", f"{mock_cid}.json")
    with open(local_path, "w") as f:
        json.dump({
            "batchID": batch_id,
            "timestamp": int(time.time()),
            "telemetry": telemetry_data
        }, f, indent=4)
        
    print(f"[INFO] Local Mock IPFS upload saved: {local_path} (CID: {mock_cid})")
    return mock_cid

@app.route('/update', methods=['POST'])
def update_from_esp32():
    try:
        data = request.json
        batch_id = int(data['batchID'])
        ai_result = int(data['result'])
        age = int(data['age'])
        
        # Capture raw telemetry inputs
        telemetry = {
            "temp": data.get("temp", 28.5),
            "hum": data.get("hum", 55.0),
            "co2": data.get("co2", 2600.0),
            "nh3": data.get("nh3", 25.0),
            "light": data.get("light", 15.0)
        }
        
        # Upload data to IPFS
        ipfs_cid = upload_to_ipfs(batch_id, telemetry)
        
        # Build Transaction
        nonce = w3.eth.get_transaction_count(ORACLE_ADDRESS)
        tx = contract.functions.updateHealth(batch_id, ai_result, age, ipfs_cid).build_transaction({
            'from': ORACLE_ADDRESS,
            'nonce': nonce,
            'gas': 300000,
            'gasPrice': w3.eth.gas_price if hasattr(w3.eth, 'gas_price') else w3.to_wei('1', 'gwei')
        })
        
        # Sign and Send
        signed_tx = w3.eth.account.sign_transaction(tx, private_key=ORACLE_PRIVATE_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
        
        return jsonify({"status": "Success", "tx_hash": tx_hash.hex(), "ipfsCID": ipfs_cid})
    except Exception as e:
        return jsonify({"status": "Error", "message": str(e)}), 400

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
