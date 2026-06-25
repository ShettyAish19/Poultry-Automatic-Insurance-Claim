import streamlit as st
from web3 import Web3
from flask import Flask, request, jsonify
import threading
import json
import os
import hashlib
import time
import requests

from farmer_registry import BATCH_FARMERS, get_known_accounts, farmer_name_for_batch, batch_for_address


# --- HELPERS FOR TIMELINE ---
def fetch_lifecycle_timeline(batch_id):
    """Queries contract events from Ganache using get_logs and builds a supply chain timeline."""
    timeline = []
    
    # 1. Fetch Registrations
    try:
        b = contract.functions.batches(batch_id).call()
        if b[6]: # exists
            timeline.append({
                "type": "Registration",
                "block": 0,
                "tx_hash": "Initial Setup",
                "title": "🐣 Batch Registered & Incubated",
                "details": f"Registered Farmer: **{farmer_name_for_batch(batch_id) or b[1]}**\n\nOwner address: `{b[1]}`\n\nInitial stage: `Farm`"
            })
    except Exception as ex:
        print("Error checking batch registration:", ex)
    
    # 2. Fetch Transfered events using get_logs
    try:
        transfers = contract.events.Transfered.get_logs(from_block=0)
        for e in transfers:
            if e.args.batchID == batch_id:
                stage_map = {0: "Hatchery", 1: "Farm", 2: "Processing", 3: "Distribution", 4: "Retail"}
                timeline.append({
                    "type": "Transfer",
                    "block": e.blockNumber,
                    "tx_hash": e.transactionHash.hex(),
                    "title": f"🚚 Stage Moved: {stage_map.get(e.args.stage, 'Unknown')}",
                    "details": f"**From**: `{e.args['from']}`\n\n**To**: `{e.args['to']}`"
                })
    except Exception as ex:
        print("Error fetching transfers:", ex)
        
    # 3. Fetch HealthAlert events using get_logs
    try:
        alerts = contract.events.HealthAlert.get_logs(from_block=0)
        for e in alerts:
            if e.args.batchID == batch_id:
                status_map = {0: "✅ Healthy Status Logged", 1: "⚠️ Warning Status Logged", 2: "🚨 Outbreak Quarantine Triggered"}
                timeline.append({
                    "type": "HealthAlert",
                    "block": e.blockNumber,
                    "tx_hash": e.transactionHash.hex(),
                    "title": f"🩺 AI Oracle Health Alert: {status_map.get(e.args.status, 'Unknown')}",
                    "details": f"Logged by authorized AI Oracle at Block `{e.blockNumber}`."
                })
    except Exception as ex:
        print("Error fetching health alerts:", ex)

    # 4. Fetch Payout events using get_logs
    try:
        payouts = contract.events.Payout.get_logs(from_block=0)
        for e in payouts:
            if e.args.batchID == batch_id:
                amount_eth = w3.from_wei(e.args.amount, 'ether')
                timeline.append({
                    "type": "Payout",
                    "block": e.blockNumber,
                    "tx_hash": e.transactionHash.hex(),
                    "title": "💰 Insurance Claim settled",
                    "details": f"Disbursed `{amount_eth} ETH` payout to current owner: `{e.args.farmer}`"
                })
    except Exception as ex:
        print("Error fetching payouts:", ex)

    # Sort timeline
    timeline.sort(key=lambda x: x["block"])
    return timeline

POULTRY_INVENTORY = {
    101: {"eggs": 1200, "chicks": 180, "chickens": 620},
    102: {"eggs": 1450, "chicks": 170, "chickens": 630},
    103: {"eggs": 1100, "chicks": 160, "chickens": 640},
    104: {"eggs": 1300, "chicks": 150, "chickens": 700},
    105: {"eggs": 950,  "chicks": 140, "chickens": 630},
}

ETH_TO_INR = 280000  # Approximate display conversion rate

def eth_to_inr(amount_eth):
    return amount_eth * ETH_TO_INR


def format_eth_inr(amount_eth, precision=4):
    return f"{amount_eth:.{precision}f} ETH (~₹{eth_to_inr(amount_eth):,.0f})"


def get_batch_poultry_details(batch_id):
    return POULTRY_INVENTORY.get(batch_id, {"eggs": 0, "chicks": 0, "chickens": 0})


def get_isolation_recommendations(telemetry_data):
    if not telemetry_data:
        return []

    alerts = []
    temp = telemetry_data.get("temp", 0)
    hum = telemetry_data.get("hum", 0)
    co2 = telemetry_data.get("co2", 0)
    nh3 = telemetry_data.get("nh3", 0)

    if temp > 30:
        alerts.append("Heat Alert: isolate heat-sensitive chicks and laying hens into cooler, ventilated pens.")
    if hum > 65:
        alerts.append("Humidity Alert: protect eggs and young birds by creating dry separation zones.")
    if co2 > 2800:
        alerts.append("Air Quality Alert: boost ventilation and relocate flocks away from stale-air sections.")
    if nh3 > 22:
        alerts.append("Ammonia Alert: quarantine affected birds and inspect litter and manure management.")

    if not alerts:
        return ["No active health alerts detected: current batch telemetry is within safe operating thresholds."]

    # Add a summary line when multiple conditions are present
    if len(alerts) > 1:
        alerts.insert(0, "Multiple health alerts detected: apply targeted isolation and corrective actions immediately.")

    return alerts

# --- 1. BLOCKCHAIN CONFIGURATION ---
GANACHE_URL = "http://127.0.0.1:7545" 
w3 = Web3(Web3.HTTPProvider(GANACHE_URL))

if w3.is_connected():
    print("[OK] Python is successfully connected to Ganache!")
else:
    print("[ERROR] Python CANNOT connect to Ganache. Check port 7545!")

# --- MANDATORY CONFIGURATION ---
# 1. Paste ONLY your Private Key from Ganache (Account #0 - Deployer)
PRIVATE_KEY_INPUT = "0x6cbed15c793ce57650b9877cf6fa156fbef513c4e6134f022a85b1ffdd59b2a1"

# 2. Automatically derive the correct Checksum Address from the Key
# This prevents the "checksum address" error entirely
oracle_account = w3.eth.account.from_key(PRIVATE_KEY_INPUT)
ORACLE_ADDRESS = oracle_account.address
ORACLE_PRIVATE_KEY = PRIVATE_KEY_INPUT

# 3. *** IMPORTANT: Update this with your deployed contract address ***
# Go to https://remix.ethereum.org, deploy PoultrySupplyChain.sol with:
#   - EVM Version: london (to avoid PUSH0 opcode issues)
#   - Fund with 10 ETH
#   - Constructor param (AI Oracle): 0x4939e30F8A95D284b592843bA3e8972Ed02134BB
# Then copy the contract address here:
CONTRACT_ADDRESS = w3.to_checksum_address("0xe78A0F7E598Cc8b0Bb87894B0F60dD2a88d6a8Ab")

# 4. Your ABI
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


def account_label(addr):
    cs = w3.to_checksum_address(addr)
    return get_known_accounts().get(cs, f"{addr[:10]}...{addr[-6:]}")


def party_label(batch_id, addr):
    info = BATCH_FARMERS.get(batch_id)
    if info and w3.to_checksum_address(info["address"]) == w3.to_checksum_address(addr):
        return f"Farmer — {info['name']}"
    return account_label(addr)


def payout_farmer_label(batch_id, farmer_addr):
    return farmer_name_for_batch(batch_id) or account_label(farmer_addr)


def owner_display_label(batch_id, addr):
    if not addr:
        return "Unknown"

    checksum_addr = w3.to_checksum_address(addr)
    base_name = get_known_accounts().get(checksum_addr, f"{checksum_addr[:10]}...{checksum_addr[-6:]}")
    batch_owned = batch_for_address(addr)
    if batch_owned:
        return f"{base_name} (Batch #{batch_owned})"
    return base_name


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
        
        # Upload data to IPFS (real Pinata upload or local mock storage fallback)
        ipfs_cid = upload_to_ipfs(batch_id, telemetry)
        
        # Build Transaction calling updateHealth with the CID parameter
        nonce = w3.eth.get_transaction_count(ORACLE_ADDRESS)
        tx = contract.functions.updateHealth(batch_id, ai_result, age, ipfs_cid).build_transaction({
            'from': ORACLE_ADDRESS,
            'nonce': nonce,
            'gas': 300000,
            'gasPrice': w3.to_wei('1', 'gwei')
        })
        
        # Sign and Send
        signed_tx = w3.eth.account.sign_transaction(tx, private_key=ORACLE_PRIVATE_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
        
        return jsonify({"status": "Success", "tx_hash": tx_hash.hex(), "ipfsCID": ipfs_cid})
    except Exception as e:
        return jsonify({"status": "Error", "message": str(e)}), 400

def run_flask():
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)

if "flask_thread" not in st.session_state:
    thread = threading.Thread(target=run_flask, daemon=True)
    thread.start()
    st.session_state.flask_thread = True

# --- 3. STREAMLIT DASHBOARD ---
st.set_page_config(page_title="Poultry DApp Dashboard", page_icon="🐔", layout="wide")

# Custom Premium Styling
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&display=swap');
    
    /* Global Font & Background overrides */
    html, body, [data-testid="stAppViewContainer"], .main {
        font-family: 'Outfit', sans-serif !important;
        background: radial-gradient(circle at 50% 0%, #1e1b4b 0%, #0b0f19 60%, #030712 100%) !important;
        color: #f8fafc !important;
    }
    
    [data-testid="stHeader"] {
        background: transparent !important;
    }
    
    .block-container {
        padding-top: 2.5rem !important;
        padding-bottom: 3rem !important;
        max-width: 1300px !important;
    }
    
    h1 {
        background: linear-gradient(135deg, #38bdf8 0%, #818cf8 50%, #a78bfa 100%) !important;
        -webkit-background-clip: text !important;
        -webkit-text-fill-color: transparent !important;
        font-weight: 800 !important;
        font-size: 2.6rem !important;
        letter-spacing: -0.02em !important;
        text-align: center !important;
        margin-bottom: 0.5rem !important;
    }
    
    h2, h3, h4, h5, h6 {
        color: #818cf8 !important;
        font-family: 'Outfit', sans-serif !important;
        font-weight: 700 !important;
        letter-spacing: -0.01em !important;
    }
    
    /* Buttons styling */
    .stButton>button {
        background: linear-gradient(135deg, #6366f1 0%, #3b82f6 100%) !important;
        color: #ffffff !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
        padding: 10px 24px !important;
        border-radius: 10px !important;
        font-weight: 700 !important;
        font-size: 0.95rem !important;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
        box-shadow: 0 4px 15px rgba(99, 102, 241, 0.25) !important;
    }
    .stButton>button:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 8px 25px rgba(99, 102, 241, 0.45) !important;
        border-color: rgba(255, 255, 255, 0.2) !important;
    }
    .stButton>button:active {
        transform: translateY(1px) !important;
    }
    
    /* Metric cards */
    .metric-card {
        background: rgba(30, 41, 59, 0.45) !important;
        backdrop-filter: blur(16px) !important;
        -webkit-backdrop-filter: blur(16px) !important;
        border: 1px solid rgba(99, 102, 241, 0.15) !important;
        border-radius: 16px !important;
        padding: 24px !important;
        margin-bottom: 20px !important;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37) !important;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
    }
    .metric-card:hover {
        border-color: rgba(99, 102, 241, 0.35) !important;
        transform: translateY(-4px) !important;
        box-shadow: 0 12px 40px 0 rgba(99, 102, 241, 0.18) !important;
    }
    .metric-label {
        font-size: 0.8rem !important;
        color: #a5b4fc !important;
        text-transform: uppercase !important;
        font-weight: 700 !important;
        letter-spacing: 0.10em !important;
    }
    .metric-val {
        font-size: 2rem !important;
        font-weight: 800 !important;
        color: #ffffff !important;
        margin-top: 8px !important;
        text-shadow: 0 0 15px rgba(99, 102, 241, 0.2);
    }
    
    /* Badges */
    .badge {
        padding: 6px 14px !important;
        border-radius: 9999px !important;
        font-size: 0.8rem !important;
        font-weight: 700 !important;
        letter-spacing: 0.05em !important;
        text-transform: uppercase !important;
        display: inline-block !important;
        box-shadow: 0 4px 10px rgba(0, 0, 0, 0.15) !important;
    }
    .badge-healthy {
        background: rgba(16, 185, 129, 0.15) !important;
        color: #34d399 !important;
        border: 1px solid rgba(16, 185, 129, 0.3) !important;
    }
    .badge-warning {
        background: rgba(245, 158, 11, 0.15) !important;
        color: #fbbf24 !important;
        border: 1px solid rgba(245, 158, 11, 0.3) !important;
    }
    .badge-outbreak {
        background: rgba(239, 68, 68, 0.15) !important;
        color: #f87171 !important;
        border: 1px solid rgba(239, 68, 68, 0.3) !important;
    }
    
    /* Supply chain stage indicator items */
    .stage-item {
        border-radius: 12px !important;
        padding: 14px 8px !important;
        text-align: center !important;
        font-size: 0.85rem !important;
        font-weight: 700 !important;
        letter-spacing: 0.02em !important;
        transition: all 0.3s ease !important;
        box-shadow: 0 4px 12px rgba(0,0,0,0.1) !important;
        line-height: 1.5 !important;
    }
    .stage-item-current {
        background: rgba(99, 102, 241, 0.25) !important;
        color: #e0e7ff !important;
        border: 2px solid #6366f1 !important;
        box-shadow: 0 0 15px rgba(99, 102, 241, 0.35) !important;
    }
    .stage-item-completed {
        background: rgba(16, 185, 129, 0.15) !important;
        color: #34d399 !important;
        border: 1px solid rgba(16, 185, 129, 0.4) !important;
    }
    .stage-item-pending {
        background: rgba(15, 23, 42, 0.4) !important;
        color: #475569 !important;
        border: 1px dashed rgba(100, 116, 139, 0.3) !important;
        opacity: 0.75 !important;
    }
    .stage-item-pending .stage-icon {
        display: inline-block !important;
        width: 18px !important;
        height: 18px !important;
        border: 2px solid #475569 !important;
        border-radius: 50% !important;
        margin-right: 5px !important;
        vertical-align: middle !important;
        position: relative !important;
        top: -1px !important;
    }
    
    /* Native Streamlit metrics layout styling */
    [data-testid="stMetric"] {
        background: rgba(30, 41, 59, 0.45) !important;
        backdrop-filter: blur(12px) !important;
        border: 1px solid rgba(255, 255, 255, 0.06) !important;
        border-radius: 14px !important;
        padding: 16px 20px !important;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25) !important;
        transition: all 0.3s ease !important;
    }
    [data-testid="stMetric"]:hover {
        border-color: rgba(99, 102, 241, 0.25) !important;
        transform: translateY(-2px) !important;
    }
    [data-testid="stMetricLabel"] {
        color: #cbd5e1 !important;
        font-weight: 600 !important;
        font-size: 0.85rem !important;
        text-transform: uppercase !important;
        letter-spacing: 0.05em !important;
    }
    [data-testid="stMetricValue"] {
        color: #ffffff !important;
        font-size: 1.8rem !important;
        font-weight: 800 !important;
    }
    
    /* Number input form inputs custom look */
    [data-testid="stNumberInput"] input {
        background-color: rgba(15, 23, 42, 0.8) !important;
        border: 1px solid rgba(99, 102, 241, 0.25) !important;
        color: #ffffff !important;
        border-radius: 8px !important;
        padding: 8px 12px !important;
        font-weight: 600 !important;
    }
    [data-testid="stNumberInput"] input:focus {
        border-color: #6366f1 !important;
        box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.2) !important;
    }
    
    /* Expanders timeline nodes */
    [data-testid="stExpander"] {
        background: rgba(30, 41, 59, 0.35) !important;
        backdrop-filter: blur(8px) !important;
        border: 1px solid rgba(255, 255, 255, 0.05) !important;
        border-radius: 12px !important;
        margin-bottom: 12px !important;
        box-shadow: 0 4px 15px rgba(0, 0, 0, 0.15) !important;
        transition: all 0.3s ease !important;
    }
    [data-testid="stExpander"]:hover {
        border-color: rgba(99, 102, 241, 0.25) !important;
        background: rgba(30, 41, 59, 0.45) !important;
    }
    
    /* Payout log items */
    .payout-log-box {
        background: linear-gradient(135deg, rgba(30, 27, 75, 0.65) 0%, rgba(15, 23, 42, 0.85) 100%) !important;
        border: 1px solid rgba(99, 102, 241, 0.2) !important;
        border-radius: 12px !important;
        padding: 16px !important;
        margin-bottom: 12px !important;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3) !important;
        transition: all 0.3s ease !important;
        color: #cbd5e1 !important;
    }
    .payout-log-box:hover {
        border-color: rgba(99, 102, 241, 0.45) !important;
        transform: translateY(-2px) !important;
    }
    </style>
""", unsafe_allow_html=True)

# Title
st.markdown("<h1>🐔 Intelligent Poultry Supply Chain & Insurance DApp</h1>", unsafe_allow_html=True)
st.markdown("<p style='text-align: center; color: #a5b4fc; font-size: 1.1rem; margin-bottom: 2rem;'>Immutably tracking chicken lifecycles and automating insurance payouts using TinyML and IPFS</p>", unsafe_allow_html=True)
st.divider()

# Session State for active Batch ID
if "active_batch" not in st.session_state:
    st.session_state.active_batch = None

# Left column controls, Right column info
col_ctrl, col_logs = st.columns([1, 1])

with col_ctrl:
    st.markdown("### 🎛️ Dashboard Controls")
    
    # Input Batch ID
    batch_id_input = st.number_input(
        "Select / Enter Batch ID",
        min_value=1,
        value=101,
        help="Input a registered batch ID to read from blockchain state."
    )
    
    # Fetch Data Button
    if st.button("🔍 Fetch Batch Data"):
        st.session_state.active_batch = batch_id_input
        st.rerun()

with col_logs:
    st.markdown("### 📜 Real-time Payout Logs (Ganache)")
    try:
        all_events = contract.events.Payout.get_logs(from_block=0)

        if not all_events:
            st.info("No insurance payouts recorded on the blockchain yet.")
        else:
            for e in all_events:
                farmer_display = payout_farmer_label(e.args.batchID, e.args.farmer)
                st.markdown(f"""
                <div class='payout-log-box'>
                    <span style='color: #a5b4fc; font-weight: bold;'>&#128176; Payout Settled</span>
                    &nbsp;<span style='background:rgba(99,102,241,0.15);color:#a5b4fc;padding:2px 8px;
                    border-radius:8px;font-size:0.75rem;font-weight:700;'>Batch #{e.args.batchID}</span><br>
                    <span style='color:#94a3b8;font-size:0.85rem;'>Farmer:</span>
                    <b style='color:#e0e7ff;'>{farmer_display}</b><br>
                    <code style='color:#64748b;font-size:0.75rem;'>{e.args.farmer}</code><br>
                    <span style='color:#94a3b8;font-size:0.85rem;'>Amount:</span>
                    <span style='color: #6ee7b7; font-weight: bold;'>{w3.from_wei(e.args.amount, 'ether')} ETH</span>
                    &nbsp;<span style='background:rgba(16,185,129,0.12);color:#34d399;padding:2px 8px;
                    border-radius:8px;font-size:0.73rem;font-weight:700;'>AUTO-PAID</span>
                </div>
                """, unsafe_allow_html=True)
    except Exception as e:
        st.write(f"Unable to query payout events: {e}")

st.divider()

# Main Batch Query Block
if st.session_state.active_batch is None:
    st.info("👋 Welcome! Please enter a Batch ID on the left and click **Fetch Batch Data** to load metrics.")
else:
    try:
        b = contract.functions.batches(st.session_state.active_batch).call()
        
        if not b[6]: # exists field
            st.warning(f"⚠️ Batch {st.session_state.active_batch} is not registered on-chain. Deploy/Register it in Remix first!")
            

        else:
            st.markdown(f"## 📦 Tracking Batch ID: #{st.session_state.active_batch}")
            _batch_farmer = farmer_name_for_batch(st.session_state.active_batch)
            if _batch_farmer:
                st.markdown(
                    f"<p style='color:#a5b4fc;font-size:1.05rem;margin-top:-0.5rem;'>"
                    f"Registered Farmer: <b style='color:#e0e7ff;'>{_batch_farmer}</b></p>",
                    unsafe_allow_html=True,
                )
            
            # A. Visual supply chain timeline path
            stage_names = ["Hatchery", "Farm", "Processing", "Distribution", "Retail"]
            current_stage_idx = b[3] # currentStage enum
            
            st.write("")
            st.markdown("#### 🚚 Supply Chain Journey Progress")
            cols = st.columns(len(stage_names))
            stage_icons = ["🐣", "🌾", "🏭", "🚛", "🛒"]
            for i, name in enumerate(stage_names):
                with cols[i]:
                    if i == current_stage_idx:
                        st.markdown(f"<div class='stage-item stage-item-current'>📍 {name}</div>", unsafe_allow_html=True)
                    elif i < current_stage_idx:
                        st.markdown(f"<div class='stage-item stage-item-completed'>&#10003; {name}</div>", unsafe_allow_html=True)
                    else:
                        st.markdown(f"<div class='stage-item stage-item-pending'><span class='stage-icon'></span>{name}</div>", unsafe_allow_html=True)
            
            st.write("")

            # B. Transfer Batch Panel
            st.markdown("#### 🔄 Transfer Batch Ownership")
            with st.expander("Transfer this batch to a new owner / stage", expanded=False):

                # Quarantine hard-stop
                if b[4] == 2:
                    st.error(
                        "🚨 **Outbreak Quarantine Active** — The smart contract blocks all transfers "
                        "when health status is Outbreak (status 2). This batch cannot be moved to "
                        "the next stage until quarantine is lifted on-chain."
                    )
                else:
                    # Ganache deterministic accounts for easy selection
                    ganache_accounts = {
                        "Account #0 — Deployer/Insurer": {
                            "address": "0x90F8bf6A479f320ead074411a4B0e7944Ea8c9C1",
                            "key": "0x4f3edf983ac636a65a842ce7c78d9aa706d3b113bce9c46f30d7d21715b23b1d",
                        },
                        "Account #1 — Oracle": {
                            "address": "0xFFcf8FDEE72ac11b5c542428B35EEF5769C409f0",
                            "key": "0x6cbed15c793ce57650b9877cf6fa156fbef513c4e6134f022a85b1ffdd59b2a1",
                        },
                        "Account #2 — Farmer": {
                            "address": "0x22d491Bde2303f2f43325b2108D26f1eAbA1e32b",
                            "key": "0x6370fd033278c143179d81c5526140625662b8daa446c22ee2d73db3707e620c",
                        },
                        "Account #3 — Processor": {
                            "address": "0xE11BA2b4D45Eaed5996Cd0823791E0C93114882d",
                            "key": "0x646f1ce2fdad0e6deeeb5c7e8e5543bdde65e86029e2fd9fc169899c440a7913",
                        },
                        "Account #4 — Distributor": {
                            "address": "0xd03ea8624C8C5987235048901fB614fDcA89b117",
                            "key": "0xadd53f9a7e588d003326d1cbf9e4a43c061aadd9bc938c843a79e7b4fd2ad743",
                        },
                        "Account #5 — Retailer": {
                            "address": "0x95cED938F7991cd0dFcb48F0a06a40FA1aF46EBC",
                            "key": "0x395df67f0c2d2d9fe1ad08d1bc8b6627011959b79c53d7dd6a3536a33ab8a4fd",
                        },
                    }

                    # Enrich labels with farmer names and batch ownership where available.
                    enriched_ganache_accounts = {}
                    for label, info in ganache_accounts.items():
                        enriched_label = owner_display_label(st.session_state.active_batch, info["address"])
                        if label.startswith("Account #") and "Farmer" not in enriched_label:
                            enriched_label = f"{label} — {enriched_label}"
                        enriched_ganache_accounts[enriched_label] = info
                    ganache_accounts = enriched_ganache_accounts

                    stage_options = {
                        "0 — Hatchery": 0,
                        "1 — Farm": 1,
                        "2 — Processing": 2,
                        "3 — Distribution": 3,
                        "4 — Retail": 4,
                    }

                    current_owner_addr = b[1]

                    # Auto-detect which ganache account is the current owner
                    owner_key_list = list(ganache_accounts.keys())
                    auto_signer_label = None
                    for label, info in ganache_accounts.items():
                        if info["address"].lower() == current_owner_addr.lower():
                            auto_signer_label = label
                            break

                    current_owner_display = owner_display_label(st.session_state.active_batch, current_owner_addr)
                    if auto_signer_label:
                        st.markdown(
                            f"**Signing as (current owner):** `{current_owner_addr}` — {current_owner_display}"
                        )
                        signer_label = auto_signer_label
                    else:
                        st.warning(
                            f"Current owner `{current_owner_addr}` is not in the known "
                            "Ganache accounts list. Manually select the signer below."
                        )
                        signer_label = st.selectbox(
                            "Sign as (current owner)",
                            options=owner_key_list,
                            key="signer_select"
                        )

                    t_col1, t_col2 = st.columns(2)
                    with t_col1:
                        # Default new_owner to the next logical account (not the current owner)
                        default_new_idx = 0
                        for i, (label, info) in enumerate(ganache_accounts.items()):
                            if info["address"].lower() != current_owner_addr.lower():
                                default_new_idx = i
                                break
                        new_owner_label = st.selectbox(
                            "New owner",
                            options=owner_key_list,
                            index=default_new_idx,
                            help="The account that will receive ownership.",
                            key="new_owner_select"
                        )
                    with t_col2:
                        next_stage_label = st.selectbox(
                            "Next stage",
                            options=list(stage_options.keys()),
                            index=min(current_stage_idx + 1, len(stage_options) - 1),
                            key="next_stage_select"
                        )

                    if st.button("🚀 Execute Transfer", key="transfer_btn"):
                        signer_info    = ganache_accounts[signer_label]
                        new_owner_info = ganache_accounts[new_owner_label]
                        next_stage_val = stage_options[next_stage_label]

                        if signer_info["address"].lower() != current_owner_addr.lower():
                            st.error(
                                f"Signer `{signer_info['address']}` does not match "
                                f"current owner `{current_owner_addr}`. Pick the correct account."
                            )
                        else:
                            try:
                                with st.spinner("Broadcasting transaction to Ganache..."):
                                    nonce = w3.eth.get_transaction_count(signer_info["address"])
                                    tx = contract.functions.transferBatch(
                                        st.session_state.active_batch,
                                        w3.to_checksum_address(new_owner_info["address"]),
                                        next_stage_val,
                                    ).build_transaction({
                                        "from": signer_info["address"],
                                        "nonce": nonce,
                                        "gas": 200_000,
                                        "gasPrice": w3.to_wei("2", "gwei"),
                                    })
                                    signed = w3.eth.account.sign_transaction(tx, signer_info["key"])
                                    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
                                    w3.eth.wait_for_transaction_receipt(tx_hash)

                                stage_name_map = {0: "Hatchery", 1: "Farm", 2: "Processing", 3: "Distribution", 4: "Retail"}
                                st.success(
                                    f"Transfer successful! Batch #{st.session_state.active_batch} "
                                    f"moved to **{stage_name_map[next_stage_val]}** stage. "
                                    f"New owner: `{new_owner_info['address']}`"
                                )
                                st.markdown(f"**Tx hash:** `{tx_hash.hex()}`")
                                st.rerun()
                            except Exception as transfer_err:
                                st.error(f"Transfer failed: {transfer_err}")

            st.write("")

            # C. Batch State Metadata Cards
            col_m1, col_m2, col_m3 = st.columns(3)
            
            status_map = {0: "Healthy", 1: "Warning", 2: "Outbreak"}
            status_badges = {
                0: "<span class='badge badge-healthy'>✅ Healthy</span>",
                1: "<span class='badge badge-warning'>⚠️ Warning</span>",
                2: "<span class='badge badge-outbreak'>🚨 Outbreak Quarantine</span>"
            }
            
            with col_m1:
                st.markdown(f"""
                <div class='metric-card'>
                    <div class='metric-label'>🐔 Poultry Lifecycle Age</div>
                    <div class='metric-val'>{b[2]} Weeks</div>
                </div>
                """, unsafe_allow_html=True)
            
            with col_m2:
                st.markdown(f"""
                <div class='metric-card'>
                    <div class='metric-label'>🩺 TinyML Classification</div>
                    <div style='margin-top: 10px;'>{status_badges.get(b[4], 'Unknown')}</div>
                </div>
                """, unsafe_allow_html=True)
                
            with col_m3:
                ins_status = "<span class='badge badge-outbreak'>🚨 CLAIM SETTLED</span>" if b[5] else "<span class='badge badge-healthy'>🛡️ Active Protection</span>"
                st.markdown(f"""
                <div class='metric-card'>
                    <div class='metric-label'>🛡️ Smart Contract Insurance</div>
                    <div style='margin-top: 10px;'>{ins_status}</div>
                </div>
                """, unsafe_allow_html=True)

            # ── OUTBREAK INSURANCE ALERT — shown only when TinyML detects Outbreak ──
            if b[4] == 2:
                # Gather outbreak-specific data
                _ob_age        = b[2]
                _ob_claimed    = b[5]
                _ob_owner      = b[1]
                _ob_insurer    = contract.functions.insurer().call()
                _ob_coverage   = 0.05 if _ob_age > 8 else 0.01
                _ob_pool       = float(w3.from_wei(w3.eth.get_balance(CONTRACT_ADDRESS), "ether"))

                def _ob_lbl(a):
                    return party_label(st.session_state.active_batch, a)

                # Fetch the payout tx for this batch
                _ob_payouts = []
                try:
                    for _p in contract.events.Payout.get_logs(from_block=0):
                        if _p.args.batchID == st.session_state.active_batch:
                            _ob_payouts.append({
                                "farmer": _p.args.farmer,
                                "amount": float(w3.from_wei(_p.args.amount, "ether")),
                                "block":  _p.blockNumber,
                                "tx":     _p.transactionHash.hex(),
                            })
                except Exception:
                    pass

                _ob_paid_total = sum(x["amount"] for x in _ob_payouts)

                # Header banner
                _ob_status_label = "CLAIM SETTLED" if _ob_claimed else "CLAIM IN PROGRESS"
                _ob_status_color = "#34d399" if _ob_claimed else "#f87171"
                _ob_border_color = "rgba(239,68,68,0.5)" if not _ob_claimed else "rgba(16,185,129,0.4)"

                _ob_coverage_rule = "Age &gt;8 wk &rarr; 0.05 ETH" if _ob_age > 8 else "Age &le;8 wk &rarr; 0.01 ETH"

                st.write("")
                _ob_badge_bg = "rgba(16,185,129,0.15)" if _ob_claimed else "rgba(239,68,68,0.15)"

                st.markdown(f"""
                <div style='background:linear-gradient(135deg,rgba(239,68,68,0.12) 0%,rgba(15,23,42,0.9) 100%);
                            border:2px solid {_ob_border_color};border-radius:18px;
                            padding:24px 28px;margin:8px 0 6px 0;'>
                    <div style='display:flex;align-items:center;justify-content:space-between;
                                flex-wrap:wrap;gap:10px;margin-bottom:20px;'>
                        <div style='display:flex;align-items:center;gap:12px;'>
                            <div style='font-size:2rem;'>&#128680;</div>
                            <div>
                                <div style='font-size:1.2rem;color:#fca5a5;font-weight:800;
                                            letter-spacing:-0.01em;'>TinyML Outbreak Detected</div>
                                <div style='font-size:0.82rem;color:#94a3b8;margin-top:2px;'>
                                    AI Oracle triggered automatic insurance payout for Batch #{st.session_state.active_batch}
                                </div>
                            </div>
                        </div>
                        <span style='background:{_ob_badge_bg};color:{_ob_status_color};
                                     border:1px solid {_ob_border_color};
                                     padding:6px 16px;border-radius:20px;font-size:0.82rem;font-weight:700;'>
                            {_ob_status_label}
                        </span>
                    </div>
                    <div style='display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:18px;'>
                        <div style='background:rgba(30,41,59,0.6);border-radius:12px;padding:16px 18px;'>
                            <div style='font-size:0.7rem;color:#a5b4fc;text-transform:uppercase;
                                        font-weight:700;letter-spacing:0.09em;margin-bottom:8px;'>Insurance Company (Insurer)</div>
                            <div style='font-size:1rem;color:#e0e7ff;font-weight:700;'>
                                &#127970; {_ob_lbl(_ob_insurer)}</div>
                            <div style='font-family:monospace;font-size:0.75rem;color:#64748b;margin-top:3px;'>{_ob_insurer}</div>
                            <div style='margin-top:10px;font-size:0.8rem;color:#94a3b8;'>
                                Pool balance: <b style='color:#6ee7b7;'>{_ob_pool:.4f} ETH</b></div>
                        </div>
                        <div style='background:rgba(30,41,59,0.6);border-radius:12px;padding:16px 18px;'>
                            <div style='font-size:0.7rem;color:#a5b4fc;text-transform:uppercase;
                                        font-weight:700;letter-spacing:0.09em;margin-bottom:8px;'>Insured Farmer (Claim Recipient)</div>
                            <div style='font-size:1rem;color:#e0e7ff;font-weight:700;'>
                                &#128104;&#8205;&#127806; {payout_farmer_label(st.session_state.active_batch, _ob_owner)}</div>
                            <div style='font-family:monospace;font-size:0.75rem;color:#64748b;margin-top:3px;'>{_ob_owner}</div>
                            <div style='margin-top:10px;font-size:0.8rem;color:#94a3b8;'>
                                Batch age: <b style='color:#c7d2fe;'>{_ob_age} weeks</b></div>
                        </div>
                    </div>
                    <div style='background:rgba(30,41,59,0.5);border-radius:12px;padding:16px 20px;margin-bottom:16px;'>
                        <div style='font-size:0.7rem;color:#a5b4fc;text-transform:uppercase;
                                    font-weight:700;letter-spacing:0.09em;margin-bottom:12px;'>Automatic Payout Breakdown</div>
                        <div style='display:grid;grid-template-columns:repeat(4,1fr);gap:14px;'>
                            <div>
                                <div style='color:#64748b;font-size:0.72rem;'>Trigger</div>
                                <div style='color:#fbbf24;font-size:0.88rem;font-weight:700;margin-top:3px;'>Outbreak (status 2)</div>
                            </div>
                            <div>
                                <div style='color:#64748b;font-size:0.72rem;'>Coverage Rule</div>
                                <div style='color:#e0e7ff;font-size:0.88rem;font-weight:600;margin-top:3px;'>{_ob_coverage_rule}</div>
                            </div>
                            <div>
                                <div style='color:#64748b;font-size:0.72rem;'>Entitled Payout</div>
                                <div style='color:#6ee7b7;font-size:1.1rem;font-weight:800;margin-top:3px;'>{_ob_coverage} ETH</div>
                            </div>
                            <div>
                                <div style='color:#64748b;font-size:0.72rem;'>Actual Disbursed</div>
                                <div style='color:{_ob_status_color};font-size:1.1rem;font-weight:800;margin-top:3px;'>{_ob_paid_total:.4f} ETH</div>
                            </div>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                # Payout transaction proof (rendered as Streamlit widgets, not inside HTML)
                if _ob_payouts:
                    for _op in _ob_payouts:
                        st.markdown(f"""
                        <div style='background:rgba(16,185,129,0.06);border:1px solid rgba(16,185,129,0.25);
                                    border-radius:12px;padding:14px 18px;margin-top:8px;
                                    display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;'>
                            <div>
                                <span style='color:#34d399;font-size:0.78rem;font-weight:700;'>
                                    &#10003; PAYOUT CONFIRMED ON-CHAIN
                                </span>
                                <div style='color:#94a3b8;font-size:0.78rem;margin-top:3px;'>
                                    Block #{_op["block"]} &nbsp;|&nbsp;
                                    To: <b style='color:#e0e7ff;'>{payout_farmer_label(st.session_state.active_batch, _op["farmer"])}</b>
                                </div>
                            </div>
                            <div style='text-align:right;'>
                                <div style='color:#6ee7b7;font-size:1.1rem;font-weight:800;'>
                                    {_op["amount"]:.4f} ETH
                                </div>
                                <div style='font-family:monospace;font-size:0.72rem;color:#64748b;margin-top:2px;'>
                                    {_op["tx"][:22]}...{_op["tx"][-8:]}
                                </div>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
                else:
                    st.markdown("""
                    <div style='background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.25);
                                border-radius:12px;padding:14px 18px;margin-top:8px;color:#f87171;
                                font-size:0.85rem;font-weight:600;'>
                        &#9888; Outbreak detected — payout transaction pending on blockchain.
                    </div>
                    """, unsafe_allow_html=True)

                st.write("")

            # D. Insurance Contracts & Farmer Ledger — always visible
            show_insurance = True
            if show_insurance:
                st.write("")
                st.divider()
                st.markdown("### 🛡️ Poultry Insurance — Automated Claims")
                st.markdown(
                    "<p style='color:#a5b4fc; margin-bottom:1.2rem;'>"
                    "Insurance triggers automatically when the AI Oracle reports <b>Warning (status 1)</b> "
                    "or <b>Outbreak (status 2)</b>. No manual claim needed — the smart contract pays instantly."
                    "</p>",
                    unsafe_allow_html=True,
                )

                # ── Known account labels ──────────────────────────────────
                def label(addr):
                    return party_label(st.session_state.active_batch, addr)

                # ── Build ownership chain from Transfer events (fix: use dict key 'from') ──
                farmer_chain = []
                try:
                    transfers_all = contract.events.Transfered.get_logs(from_block=0)
                    batch_transfers = sorted(
                        [e for e in transfers_all if e.args.batchID == st.session_state.active_batch],
                        key=lambda x: x.blockNumber,
                    )
                    seen = []
                    if batch_transfers:
                        for t in batch_transfers:
                            frm = t.args["from"]   # 'from' is a reserved word — must use dict access
                            if frm not in seen:
                                seen.append(frm)
                        last_to = batch_transfers[-1].args["to"]
                        if last_to not in seen:
                            seen.append(last_to)
                        farmer_chain = seen
                    else:
                        farmer_chain = [b[1]]
                except Exception:
                    farmer_chain = [b[1]]

                # ── Gather payout events keyed by farmer address ──────────
                payout_map = {}
                try:
                    all_payouts = contract.events.Payout.get_logs(from_block=0)
                    for p in all_payouts:
                        if p.args.batchID == st.session_state.active_batch:
                            addr = p.args.farmer
                            if addr not in payout_map:
                                payout_map[addr] = []
                            payout_map[addr].append({
                                "amount_eth": float(w3.from_wei(p.args.amount, "ether")),
                                "block": p.blockNumber,
                                "tx": p.transactionHash.hex(),
                            })
                except Exception:
                    pass

                # ── Insurance constants ───────────────────────────────────
                COVERAGE_YOUNG    = 0.01
                COVERAGE_OLD      = 0.05
                age_weeks         = b[2]
                entitled_coverage = COVERAGE_OLD if age_weeks > 8 else COVERAGE_YOUNG
                insurer_addr      = contract.functions.insurer().call()
                insurer_name      = label(insurer_addr)
                contract_balance  = float(w3.from_wei(w3.eth.get_balance(CONTRACT_ADDRESS), "ether"))
                health_status     = b[4]
                health_label      = {0: "Healthy", 1: "Warning", 2: "Outbreak"}.get(health_status, "Unknown")

                # ── Insurance Company banner + farmer cards ───────────────
                st.markdown(f"""
                <div style='background:linear-gradient(135deg,rgba(99,102,241,0.18) 0%,rgba(30,41,59,0.6) 100%);
                            border:1px solid rgba(99,102,241,0.35);border-radius:16px;
                            padding:20px 26px;margin-bottom:22px;'>
                    <div style='display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;'>
                        <div>
                            <div style='font-size:0.72rem;color:#a5b4fc;text-transform:uppercase;font-weight:700;letter-spacing:0.1em;'>Insurance Company</div>
                            <div style='font-size:1.3rem;color:#e0e7ff;font-weight:800;margin-top:4px;'>&#127970; {insurer_name}</div>
                            <div style='font-family:monospace;font-size:0.78rem;color:#64748b;margin-top:3px;'>{insurer_addr}</div>
                        </div>
                        <div style='text-align:right;'>
                            <div style='font-size:0.72rem;color:#a5b4fc;text-transform:uppercase;font-weight:700;letter-spacing:0.1em;'>Insurance Pool Balance</div>
                            <div style='font-size:1.5rem;color:#6ee7b7;font-weight:800;margin-top:4px;'>{contract_balance:.4f} ETH</div>
                        </div>
                    </div>
                    <div style='border-top:1px solid rgba(255,255,255,0.06);margin-top:14px;padding-top:12px;display:flex;gap:28px;flex-wrap:wrap;'>
                        <span style='color:#94a3b8;font-size:0.83rem;'>Trigger: <b style='color:#fbbf24;'>Warning (1) or Outbreak (2)</b></span>
                        <span style='color:#94a3b8;font-size:0.83rem;'>Coverage &le;8 wk: <b style='color:#c7d2fe;'>{COVERAGE_YOUNG} ETH</b></span>
                        <span style='color:#94a3b8;font-size:0.83rem;'>Coverage &gt;8 wk: <b style='color:#c7d2fe;'>{COVERAGE_OLD} ETH</b></span>
                        <span style='color:#94a3b8;font-size:0.83rem;'>Batch Health: <b style='color:#fbbf24;'>{health_label}</b></span>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                st.markdown("#### &#128104;&#8205;&#127806; Farmer Insurance Contracts")

                for idx, farmer_addr in enumerate(farmer_chain):
                    payouts_for = payout_map.get(farmer_addr, [])
                    total_paid  = sum(p["amount_eth"] for p in payouts_for)
                    is_current  = farmer_addr.lower() == b[1].lower()
                    farmer_name = (
                        farmer_name_for_batch(st.session_state.active_batch)
                        if is_current and farmer_name_for_batch(st.session_state.active_batch)
                        else label(farmer_addr)
                    )

                    if payouts_for:
                        claim_badge = f"<span style='background:rgba(16,185,129,0.15);color:#34d399;border:1px solid rgba(16,185,129,0.35);padding:4px 13px;border-radius:20px;font-size:0.8rem;font-weight:700;'>&#10003; CLAIM PAID &mdash; {total_paid:.4f} ETH</span>"
                        card_border = "rgba(16,185,129,0.3)"
                    elif health_status == 2 and is_current:
                        claim_badge = "<span style='background:rgba(239,68,68,0.15);color:#f87171;border:1px solid rgba(239,68,68,0.3);padding:4px 13px;border-radius:20px;font-size:0.8rem;font-weight:700;'>&#9888; OUTBREAK &mdash; AUTO-PAYING</span>"
                        card_border = "rgba(239,68,68,0.3)"
                    elif health_status == 1 and is_current:
                        claim_badge = "<span style='background:rgba(245,158,11,0.15);color:#fbbf24;border:1px solid rgba(245,158,11,0.3);padding:4px 13px;border-radius:20px;font-size:0.8rem;font-weight:700;'>&#9888; WARNING &mdash; CLAIM ELIGIBLE</span>"
                        card_border = "rgba(245,158,11,0.3)"
                    else:
                        claim_badge = "<span style='background:rgba(99,102,241,0.12);color:#a5b4fc;border:1px solid rgba(99,102,241,0.25);padding:4px 13px;border-radius:20px;font-size:0.8rem;font-weight:700;'>&#9679; ACTIVE PROTECTION</span>"
                        card_border = "rgba(99,102,241,0.18)"
                    owner_tag = "&nbsp;<span style='background:rgba(99,102,241,0.2);color:#a5b4fc;border:1px solid rgba(99,102,241,0.35);padding:2px 9px;border-radius:10px;font-size:0.72rem;font-weight:700;'>Current Owner</span>" if is_current else ""

                    if payouts_for:
                        rows_html = ""
                        for pr in payouts_for:
                            rows_html += f"<tr style='border-bottom:1px solid rgba(255,255,255,0.04);'><td style='padding:8px 12px;color:#6ee7b7;font-weight:700;'>{pr['amount_eth']:.4f} ETH</td><td style='padding:8px 12px;color:#94a3b8;'>Block #{pr['block']}</td><td style='padding:8px 12px;font-family:monospace;font-size:0.75rem;color:#c7d2fe;'>{pr['tx'][:20]}...{pr['tx'][-8:]}</td><td style='padding:8px 12px;'><span style='background:rgba(16,185,129,0.15);color:#34d399;padding:2px 8px;border-radius:8px;font-size:0.73rem;font-weight:700;'>AUTO-PAID</span></td></tr>"
                        payout_section = f"<div style='margin-top:14px;'><div style='font-size:0.72rem;color:#a5b4fc;text-transform:uppercase;font-weight:700;letter-spacing:0.08em;margin-bottom:8px;'>Payout History</div><table style='width:100%;border-collapse:collapse;'><thead><tr style='border-bottom:1px solid rgba(255,255,255,0.08);'><th style='padding:6px 12px;text-align:left;color:#64748b;font-size:0.73rem;'>Amount</th><th style='padding:6px 12px;text-align:left;color:#64748b;font-size:0.73rem;'>Block</th><th style='padding:6px 12px;text-align:left;color:#64748b;font-size:0.73rem;'>Tx Hash</th><th style='padding:6px 12px;text-align:left;color:#64748b;font-size:0.73rem;'>Method</th></tr></thead><tbody>{rows_html}</tbody></table></div>"
                    else:
                        payout_section = "<div style='color:#475569;font-size:0.85rem;margin-top:10px;font-style:italic;'>No outbreak claims recorded for this farmer.</div>"

                    st.markdown(f"""
                    <div style='background:rgba(15,23,42,0.65);border:1px solid {card_border};border-radius:16px;padding:22px 26px;margin-bottom:18px;'>
                        <div style='display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:10px;margin-bottom:16px;'>
                            <div>
                                <div style='font-size:0.72rem;color:#64748b;text-transform:uppercase;font-weight:700;letter-spacing:0.08em;'>Farmer #{idx+1} {owner_tag}</div>
                                <div style='font-size:1.1rem;color:#e0e7ff;font-weight:700;margin-top:5px;'>&#128104;&#8205;&#127806; {farmer_name}</div>
                                <div style='font-family:monospace;font-size:0.78rem;color:#64748b;margin-top:3px;'>{farmer_addr}</div>
                            </div>
                            <div style='margin-top:4px;'>{claim_badge}</div>
                        </div>
                        <div style='background:rgba(30,41,59,0.55);border-radius:12px;padding:16px 20px;'>
                            <div style='font-size:0.72rem;color:#a5b4fc;text-transform:uppercase;font-weight:700;letter-spacing:0.08em;margin-bottom:12px;'>Insurance Contract Terms</div>
                            <div style='display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px;'>
                                <div><div style='color:#64748b;font-size:0.73rem;'>Insurance Company</div><div style='color:#c7d2fe;font-size:0.85rem;font-weight:600;margin-top:4px;'>{insurer_name}</div></div>
                                <div><div style='color:#64748b;font-size:0.73rem;'>Insured Party (Farmer)</div><div style='color:#c7d2fe;font-size:0.85rem;font-weight:600;margin-top:4px;'>{farmer_name}</div></div>
                                <div><div style='color:#64748b;font-size:0.73rem;'>Batch ID</div><div style='color:#c7d2fe;font-size:0.85rem;font-weight:700;margin-top:4px;'>#{st.session_state.active_batch}</div></div>
                                <div><div style='color:#64748b;font-size:0.73rem;'>Payout Trigger</div><div style='color:#fbbf24;font-size:0.83rem;font-weight:600;margin-top:4px;'>Health status &ge; Warning (1)</div></div>
                                <div><div style='color:#64748b;font-size:0.73rem;'>Entitled Coverage</div><div style='color:#6ee7b7;font-size:0.85rem;font-weight:700;margin-top:4px;'>{entitled_coverage} ETH <span style='color:#64748b;font-size:0.75rem;font-weight:400;'>(age {age_weeks} wk)</span></div></div>
                                <div><div style='color:#64748b;font-size:0.73rem;'>Claim Method</div><div style='color:#a5b4fc;font-size:0.83rem;font-weight:600;margin-top:4px;'>Automatic (no manual claim)</div></div>
                            </div>
                        </div>
                        {payout_section}
                    </div>
                    """, unsafe_allow_html=True)

                    # ── "View Contract" expandable formal document ────────
                    import datetime as _dt
                    _cdate = _dt.date.today().strftime("%d %B %Y")
                    _ref   = f"INS-{st.session_state.active_batch:04d}-{farmer_addr[-6:].upper()}"
                    _stage_name = ["Hatchery","Farm","Processing","Distribution","Retail"][current_stage_idx]
                    _claim_status_text = (
                        f"SETTLED — {total_paid:.4f} ETH paid to {farmer_name}"
                        if payouts_for else "Active. No claim filed yet."
                    )
                    with st.expander(f"📄  View Insurance Contract — {farmer_name}", expanded=False):
                        st.markdown(f"""
<div style='font-family:Georgia,serif;line-height:1.85;color:#e2e8f0;'>

<div style='text-align:center;margin-bottom:24px;'>
<div style='font-size:1.35rem;font-weight:800;color:#e0e7ff;letter-spacing:0.04em;'>POULTRY LIVESTOCK INSURANCE CONTRACT</div>
<div style='font-size:0.82rem;color:#64748b;margin-top:4px;'>Smart Contract — Self-Executing on Ethereum Blockchain</div>
<div style='width:56px;height:3px;background:linear-gradient(90deg,#6366f1,#38bdf8);margin:10px auto;border-radius:2px;'></div>
</div>

<table style='width:100%;border-collapse:collapse;font-size:0.87rem;margin-bottom:20px;'>
<tr style='border-bottom:1px solid rgba(255,255,255,0.06);'><td style='padding:9px 0;color:#94a3b8;width:36%;'>Contract Reference</td><td style='padding:9px 0;color:#e0e7ff;font-weight:600;font-family:monospace;'>{_ref}</td></tr>
<tr style='border-bottom:1px solid rgba(255,255,255,0.06);'><td style='padding:9px 0;color:#94a3b8;'>Date of Issue</td><td style='padding:9px 0;color:#e0e7ff;font-weight:600;'>{_cdate}</td></tr>
<tr style='border-bottom:1px solid rgba(255,255,255,0.06);'><td style='padding:9px 0;color:#94a3b8;'>Blockchain</td><td style='padding:9px 0;color:#e0e7ff;font-weight:600;'>Ethereum — Chain ID 1337 (Ganache)</td></tr>
<tr><td style='padding:9px 0;color:#94a3b8;'>Contract Address</td><td style='padding:9px 0;color:#a5b4fc;font-family:monospace;font-size:0.8rem;'>{CONTRACT_ADDRESS}</td></tr>
</table>

<div style='color:#818cf8;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;font-size:0.88rem;margin:18px 0 8px;'>Parties</div>
<table style='width:100%;border-collapse:collapse;font-size:0.87rem;margin-bottom:20px;'>
<tr style='border-bottom:1px solid rgba(255,255,255,0.06);'>
<td style='padding:9px 0;color:#94a3b8;width:36%;'>Insurer (Party A)</td>
<td style='padding:9px 0;'><span style='color:#e0e7ff;font-weight:700;'>{insurer_name}</span><br><span style='color:#64748b;font-family:monospace;font-size:0.78rem;'>{insurer_addr}</span></td>
</tr>
<tr>
<td style='padding:9px 0;color:#94a3b8;'>Insured (Party B)</td>
<td style='padding:9px 0;'><span style='color:#e0e7ff;font-weight:700;'>{farmer_name}</span><br><span style='color:#64748b;font-family:monospace;font-size:0.78rem;'>{farmer_addr}</span></td>
</tr>
</table>

<div style='color:#818cf8;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;font-size:0.88rem;margin:18px 0 8px;'>Subject Matter</div>
<table style='width:100%;border-collapse:collapse;font-size:0.87rem;margin-bottom:20px;'>
<tr style='border-bottom:1px solid rgba(255,255,255,0.06);'><td style='padding:9px 0;color:#94a3b8;width:36%;'>Insured Asset</td><td style='padding:9px 0;color:#e0e7ff;font-weight:600;'>Poultry Batch #{st.session_state.active_batch}</td></tr>
<tr style='border-bottom:1px solid rgba(255,255,255,0.06);'><td style='padding:9px 0;color:#94a3b8;'>Batch Age</td><td style='padding:9px 0;color:#e0e7ff;font-weight:600;'>{age_weeks} week(s)</td></tr>
<tr><td style='padding:9px 0;color:#94a3b8;'>Supply Chain Stage</td><td style='padding:9px 0;color:#e0e7ff;font-weight:600;'>{_stage_name}</td></tr>
</table>

<div style='color:#818cf8;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;font-size:0.88rem;margin:18px 0 8px;'>Coverage Terms</div>
<table style='width:100%;border-collapse:collapse;font-size:0.87rem;margin-bottom:20px;'>
<tr style='border-bottom:1px solid rgba(255,255,255,0.06);'><td style='padding:9px 0;color:#94a3b8;width:36%;'>Trigger Condition</td><td style='padding:9px 0;color:#fbbf24;font-weight:600;'>AI Oracle health status &ge; Warning (1) or Outbreak (2)</td></tr>
<tr style='border-bottom:1px solid rgba(255,255,255,0.06);'><td style='padding:9px 0;color:#94a3b8;'>Payout Amount</td><td style='padding:9px 0;color:#6ee7b7;font-weight:700;'>{format_eth_inr(entitled_coverage)}</td></tr>
<tr style='border-bottom:1px solid rgba(255,255,255,0.06);'><td style='padding:9px 0;color:#94a3b8;'>Claim Process</td><td style='padding:9px 0;color:#a5b4fc;font-weight:600;'>Fully automatic — no manual step required</td></tr>
<tr style='border-bottom:1px solid rgba(255,255,255,0.06);'><td style='padding:9px 0;color:#94a3b8;'>Claim Limit</td><td style='padding:9px 0;color:#e0e7ff;font-weight:600;'>One payout per batch per ownership period</td></tr>
<tr><td style='padding:9px 0;color:#94a3b8;'>Pool Balance</td><td style='padding:9px 0;color:#6ee7b7;font-weight:700;'>{contract_balance:.4f} ETH available</td></tr>
</table>

<div style='color:#818cf8;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;font-size:0.88rem;margin:18px 0 8px;'>Claim Status</div>
<div style='background:rgba(30,41,59,0.6);border-radius:8px;padding:12px 16px;font-size:0.87rem;margin-bottom:20px;color:#e0e7ff;font-weight:600;'>{_claim_status_text}</div>

<div style='color:#818cf8;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;font-size:0.88rem;margin:18px 0 8px;'>Clauses</div>
<ol style='color:#94a3b8;font-size:0.84rem;padding-left:16px;'>
<li style='margin-bottom:7px;'>This contract is enforced by the <code style='color:#a5b4fc;'>PoultrySupplyChain</code> smart contract at <code style='color:#a5b4fc;'>{CONTRACT_ADDRESS[:14]}...{CONTRACT_ADDRESS[-6:]}</code>.</li>
<li style='margin-bottom:7px;'>The AI Oracle (<code style='color:#a5b4fc;'>{ORACLE_ADDRESS[:14]}...{ORACLE_ADDRESS[-6:]}</code>) is the sole authorised health reporter. Its reports are final once recorded on-chain.</li>
<li style='margin-bottom:7px;'>Payout is transferred directly to the wallet of the current batch owner at the time the alert is recorded.</li>
<li style='margin-bottom:7px;'>Once processed (<code style='color:#a5b4fc;'>claimProcessed = true</code>), no further payout can be issued for the same batch under the same ownership.</li>
<li style='margin-bottom:7px;'>This contract is governed solely by its Solidity code and is not subject to human discretion after deployment.</li>
</ol>

<div style='border-top:1px solid rgba(255,255,255,0.06);margin-top:22px;padding-top:16px;display:grid;grid-template-columns:1fr 1fr;gap:20px;font-size:0.84rem;'>
<div><div style='color:#64748b;margin-bottom:3px;'>Insurer (Party A)</div><div style='color:#e0e7ff;font-weight:700;'>{insurer_name}</div><div style='color:#64748b;font-family:monospace;font-size:0.76rem;margin-top:2px;'>{insurer_addr}</div><div style='color:#34d399;font-size:0.76rem;margin-top:4px;'>&#10003; Signed on deployment</div></div>
<div><div style='color:#64748b;margin-bottom:3px;'>Farmer (Party B)</div><div style='color:#e0e7ff;font-weight:700;'>{farmer_name}</div><div style='color:#64748b;font-family:monospace;font-size:0.76rem;margin-top:2px;'>{farmer_addr}</div><div style='color:#34d399;font-size:0.76rem;margin-top:4px;'>&#10003; Signed on batch registration</div></div>
</div>

</div>
                        """, unsafe_allow_html=True)
                    st.write("")  # spacing between cards

                st.divider()

            # E. Retail Stage — Insurance Summary Panel
            if current_stage_idx == 4:
                st.write("")
                st.markdown("### 🛒 Retail Stage — Insurance Policy Summary")
                st.markdown(
                    "<p style='color:#a5b4fc;margin-bottom:1.4rem;'>"
                    "Complete insurance policy breakdown for this batch at the final stage of the supply chain."
                    "</p>",
                    unsafe_allow_html=True,
                )

                # ── Derive all policy figures ─────────────────────────────
                _age        = b[2]          # weeks
                _health     = b[4]
                _claimed    = b[5]
                _owner      = b[1]

                # Sum Insured  = max possible payout pool set aside per batch
                SUM_INSURED_ETH   = 0.05    # worst-case coverage (age > 8 wk)

                # Premium rate — 2% of sum insured per week of coverage
                PREMIUM_RATE_PCT  = 2.0
                weekly_premium    = round(SUM_INSURED_ETH * PREMIUM_RATE_PCT / 100, 6)
                total_premium     = round(weekly_premium * _age, 6)

                # Policy duration = from registration (week 1) to current age
                policy_start_week = 1
                policy_end_week   = _age

                # Payout = what was actually triggered
                entitled_eth = 0.05 if _age > 8 else 0.01
                actual_payout_eth = entitled_eth if _claimed else 0.0

                # Loss ratio = payout / total_premium collected
                loss_ratio = (actual_payout_eth / total_premium * 100) if total_premium > 0 else 0.0

                # Collect all payouts for this batch
                _retail_payouts = []
                try:
                    _all_p = contract.events.Payout.get_logs(from_block=0)
                    for _p in _all_p:
                        if _p.args.batchID == st.session_state.active_batch:
                            _retail_payouts.append({
                                "farmer": _p.args.farmer,
                                "amount": float(w3.from_wei(_p.args.amount, "ether")),
                                "block":  _p.blockNumber,
                                "tx":     _p.transactionHash.hex(),
                            })
                except Exception:
                    pass

                total_disbursed = sum(x["amount"] for x in _retail_payouts)

                def _lbl(a):
                    return payout_farmer_label(st.session_state.active_batch, a)

                insurer_addr_r = contract.functions.insurer().call()
                pool_bal = float(w3.from_wei(w3.eth.get_balance(CONTRACT_ADDRESS), "ether"))

                # ── Row 1: 4 KPI metric cards ─────────────────────────────
                r1c1, r1c2, r1c3, r1c4 = st.columns(4)
                with r1c1:
                    st.markdown(f"""
                    <div class='metric-card'>
                        <div class='metric-label'>&#127959; Sum Insured</div>
                        <div class='metric-val'>{SUM_INSURED_ETH} ETH</div>
                        <div style='color:#64748b;font-size:0.78rem;margin-top:6px;'>Max payout per batch</div>
                    </div>""", unsafe_allow_html=True)
                with r1c2:
                    st.markdown(f"""
                    <div class='metric-card'>
                        <div class='metric-label'>&#128200; Premium Rate</div>
                        <div class='metric-val'>{PREMIUM_RATE_PCT}%</div>
                        <div style='color:#64748b;font-size:0.78rem;margin-top:6px;'>Per week of sum insured</div>
                    </div>""", unsafe_allow_html=True)
                with r1c3:
                    st.markdown(f"""
                    <div class='metric-card'>
                        <div class='metric-label'>&#128197; Policy Duration</div>
                        <div class='metric-val'>{_age} wks</div>
                        <div style='color:#64748b;font-size:0.78rem;margin-top:6px;'>Week {policy_start_week} &rarr; Week {policy_end_week}</div>
                    </div>""", unsafe_allow_html=True)
                with r1c4:
                    st.markdown(f"""
                    <div class='metric-card'>
                        <div class='metric-label'>&#128176; Total Premium</div>
                        <div class='metric-val'>{total_premium:.4f}</div>
                        <div style='color:#64748b;font-size:0.78rem;margin-top:6px;'>{weekly_premium:.6f} ETH/wk</div>
                    </div>""", unsafe_allow_html=True)

                st.write("")

                # ── Row 2: Payout calculation breakdown ───────────────────
                st.markdown("#### &#128202; Payout Calculation Breakdown")

                pc1, pc2 = st.columns([1, 1])
                with pc1:
                    health_color = {"Healthy": "#34d399", "Warning": "#fbbf24", "Outbreak": "#f87171"}.get(
                        {0:"Healthy",1:"Warning",2:"Outbreak"}.get(_health,""), "#94a3b8")
                    status_txt = {0:"Healthy",1:"Warning",2:"Outbreak"}.get(_health,"Unknown")
                    _payout_color = "#34d399" if total_disbursed > 0 else "#64748b"

                    st.markdown(f"""
                    <div style='background:rgba(15,23,42,0.7);border:1px solid rgba(99,102,241,0.2);
                                border-radius:14px;padding:22px 24px;height:100%;'>
                        <div style='font-size:0.72rem;color:#a5b4fc;text-transform:uppercase;
                                    font-weight:700;letter-spacing:0.08em;margin-bottom:14px;'>
                            Policy Figures
                        </div>
                        <table style='width:100%;border-collapse:collapse;font-size:0.87rem;'>
                            <tr style='border-bottom:1px solid rgba(255,255,255,0.05);'>
                                <td style='padding:8px 0;color:#94a3b8;'>Sum Insured</td>
                                <td style='padding:8px 0;color:#e0e7ff;font-weight:600;text-align:right;'>{SUM_INSURED_ETH} ETH</td>
                            </tr>
                            <tr style='border-bottom:1px solid rgba(255,255,255,0.05);'>
                                <td style='padding:8px 0;color:#94a3b8;'>Premium Rate</td>
                                <td style='padding:8px 0;color:#e0e7ff;font-weight:600;text-align:right;'>{PREMIUM_RATE_PCT}% / week</td>
                            </tr>
                            <tr style='border-bottom:1px solid rgba(255,255,255,0.05);'>
                                <td style='padding:8px 0;color:#94a3b8;'>Policy Duration</td>
                                <td style='padding:8px 0;color:#e0e7ff;font-weight:600;text-align:right;'>{_age} weeks</td>
                            </tr>
                            <tr style='border-bottom:1px solid rgba(255,255,255,0.05);'>
                                <td style='padding:8px 0;color:#94a3b8;'>Total Premium Collected</td>
                                <td style='padding:8px 0;color:#c7d2fe;font-weight:700;text-align:right;'>{total_premium:.4f} ETH</td>
                            </tr>
                            <tr style='border-bottom:1px solid rgba(255,255,255,0.05);'>
                                <td style='padding:8px 0;color:#94a3b8;'>Entitled Payout</td>
                                <td style='padding:8px 0;color:#6ee7b7;font-weight:700;text-align:right;'>{format_eth_inr(entitled_eth)}</td>
                            </tr>
                            <tr style='border-bottom:1px solid rgba(255,255,255,0.05);'>
                                <td style='padding:8px 0;color:#94a3b8;'>Actual Payout Disbursed</td>
                                <td style='padding:8px 0;font-weight:700;text-align:right;color:{_payout_color};'>
                                    {format_eth_inr(total_disbursed)}
                                </td>
                            </tr>
                            <tr style='border-bottom:1px solid rgba(255,255,255,0.05);'>
                                <td style='padding:8px 0;color:#94a3b8;'>Loss Ratio</td>
                                <td style='padding:8px 0;color:#fbbf24;font-weight:700;text-align:right;'>{loss_ratio:.1f}%</td>
                            </tr>
                            <tr>
                                <td style='padding:8px 0;color:#94a3b8;'>Final Health Status</td>
                                <td style='padding:8px 0;font-weight:700;text-align:right;color:{health_color};'>{status_txt}</td>
                            </tr>
                        </table>
                    </div>
                    """, unsafe_allow_html=True)

                with pc2:
                    # Pre-compute dynamic values to avoid nested quotes in f-string
                    _claim_color = "#34d399" if _claimed else "#a5b4fc"
                    _claim_label = "SETTLED" if _claimed else "NOT TRIGGERED"
                    # Payout formula visualised
                    st.markdown(f"""
                    <div style='background:rgba(15,23,42,0.7);border:1px solid rgba(99,102,241,0.2);
                                border-radius:14px;padding:22px 24px;height:100%;'>
                        <div style='font-size:0.72rem;color:#a5b4fc;text-transform:uppercase;
                                    font-weight:700;letter-spacing:0.08em;margin-bottom:14px;'>
                            Payout Formula
                        </div>

                        <div style='background:rgba(30,41,59,0.6);border-radius:10px;padding:14px 16px;
                                    margin-bottom:14px;font-size:0.83rem;color:#94a3b8;line-height:2;'>
                            <div style='color:#a5b4fc;font-weight:700;margin-bottom:6px;'>Premium Calculation</div>
                            Weekly Premium = Sum Insured &times; Rate<br>
                            &nbsp;&nbsp;&nbsp;&nbsp;= {SUM_INSURED_ETH} &times; {PREMIUM_RATE_PCT}%
                            &nbsp;= <b style='color:#c7d2fe;'>{weekly_premium:.6f} ETH/wk</b><br>
                            Total Premium = Weekly &times; Duration<br>
                            &nbsp;&nbsp;&nbsp;&nbsp;= {weekly_premium:.6f} &times; {_age}
                            &nbsp;= <b style='color:#c7d2fe;'>{total_premium:.4f} ETH</b>
                        </div>

                        <div style='background:rgba(30,41,59,0.6);border-radius:10px;padding:14px 16px;
                                    font-size:0.83rem;color:#94a3b8;line-height:2;'>
                            <div style='color:#a5b4fc;font-weight:700;margin-bottom:6px;'>Payout Calculation</div>
                            If age &le; 8 wk &rarr; Payout = <b style='color:#6ee7b7;'>0.01 ETH</b><br>
                            If age &gt; 8 wk &rarr; Payout = <b style='color:#6ee7b7;'>0.05 ETH</b><br>
                            Batch age = {_age} wk &rarr; Entitled = <b style='color:#6ee7b7;'>{entitled_eth} ETH</b><br>
                            Trigger = <b style='color:#fbbf24;'>Health &ge; Warning (status 1)</b><br>
                            Claim status = <b style='color:{_claim_color};'>{_claim_label}</b>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                st.write("")

                # ── Row 3: Per-farmer disbursement table ──────────────────
                st.markdown("#### &#128104;&#8205;&#127806; Disbursement Ledger")
                if _retail_payouts:
                    # Build table rows
                    rows_html = ""
                    for i, pr in enumerate(_retail_payouts):
                        rows_html += f"""
                        <tr style='border-bottom:1px solid rgba(255,255,255,0.04);'>
                            <td style='padding:10px 14px;color:#94a3b8;'>{i+1}</td>
                            <td style='padding:10px 14px;'>
                                <div style='color:#e0e7ff;font-weight:600;'>{_lbl(pr["farmer"])}</div>
                                <div style='font-family:monospace;font-size:0.75rem;color:#64748b;margin-top:2px;'>{pr["farmer"]}</div>
                            </td>
                            <td style='padding:10px 14px;color:#6ee7b7;font-weight:700;'>{pr["amount"]:.4f} ETH</td>
                            <td style='padding:10px 14px;color:#94a3b8;'>Block #{pr["block"]}</td>
                            <td style='padding:10px 14px;font-family:monospace;font-size:0.75rem;color:#c7d2fe;'>{pr["tx"][:16]}...{pr["tx"][-8:]}</td>
                            <td style='padding:10px 14px;'>
                                <span style='background:rgba(16,185,129,0.15);color:#34d399;padding:3px 10px;
                                             border-radius:8px;font-size:0.75rem;font-weight:700;'>AUTO-PAID</span>
                            </td>
                        </tr>"""

                    st.markdown(f"""
                    <div style='background:rgba(15,23,42,0.7);border:1px solid rgba(99,102,241,0.2);
                                border-radius:14px;overflow:hidden;margin-bottom:18px;'>
                        <table style='width:100%;border-collapse:collapse;'>
                            <thead>
                                <tr style='background:rgba(30,41,59,0.8);border-bottom:1px solid rgba(255,255,255,0.08);'>
                                    <th style='padding:10px 14px;text-align:left;color:#64748b;font-size:0.75rem;font-weight:700;'>#</th>
                                    <th style='padding:10px 14px;text-align:left;color:#64748b;font-size:0.75rem;font-weight:700;'>Farmer</th>
                                    <th style='padding:10px 14px;text-align:left;color:#64748b;font-size:0.75rem;font-weight:700;'>Amount Paid</th>
                                    <th style='padding:10px 14px;text-align:left;color:#64748b;font-size:0.75rem;font-weight:700;'>Block</th>
                                    <th style='padding:10px 14px;text-align:left;color:#64748b;font-size:0.75rem;font-weight:700;'>Tx Hash</th>
                                    <th style='padding:10px 14px;text-align:left;color:#64748b;font-size:0.75rem;font-weight:700;'>Method</th>
                                </tr>
                            </thead>
                            <tbody>{rows_html}</tbody>
                            <tfoot>
                                <tr style='background:rgba(30,41,59,0.6);border-top:1px solid rgba(255,255,255,0.08);'>
                                    <td colspan='2' style='padding:10px 14px;color:#a5b4fc;font-weight:700;font-size:0.85rem;'>Total Disbursed</td>
                                    <td style='padding:10px 14px;color:#6ee7b7;font-weight:800;font-size:1rem;'>{total_disbursed:.4f} ETH</td>
                                    <td colspan='3' style='padding:10px 14px;color:#64748b;font-size:0.8rem;'>
                                        Pool remaining: {pool_bal:.4f} ETH &nbsp;|&nbsp; Loss ratio: {loss_ratio:.1f}%
                                    </td>
                                </tr>
                            </tfoot>
                        </table>
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    st.info("No insurance payouts have been disbursed for this batch.")

                st.divider()

            cid = b[7] # ipfsCID
            if cid:
                st.markdown("### 🌡️ Edge Telemetry Sensor Logs (IPFS)")
                st.markdown(f"🔗 **IPFS Hash (Content Identifier)**: `{cid}`")
                
                # Fetch data
                telemetry_data = None
                if cid.startswith("QmMock"):
                    local_path = os.path.join("mock_ipfs_storage", f"{cid}.json")
                    if os.path.exists(local_path):
                        with open(local_path, "r") as f:
                            ipfs_content = json.load(f)
                        telemetry_data = ipfs_content.get("telemetry")
                else:
                    gateway_url = f"https://ipfs.io/ipfs/{cid}"
                    with st.spinner("Fetching logs from IPFS gateway..."):
                        try:
                            res = requests.get(gateway_url, timeout=5)
                            if res.status_code == 200:
                                telemetry_data = res.json().get("telemetry")
                        except Exception as ex:
                            st.error(f"Error fetching from gateway: {ex}")
                
                if telemetry_data:
                    # Render parameters in attractive dials / metrics
                    col_t1, col_t2, col_t3, col_t4, col_t5 = st.columns(5)
                    
                    with col_t1:
                        temp_val = telemetry_data.get("temp", 0)
                        temp_color = "🔴" if temp_val > 30 else "🟢"
                        st.metric("Temperature", f"{temp_val} °C", delta=f"{temp_color} limit: 30°C")
                    with col_t2:
                        hum_val = telemetry_data.get("hum", 0)
                        hum_color = "🟡" if hum_val > 65 else "🟢"
                        st.metric("Humidity", f"{hum_val} %", delta=f"{hum_color} limit: 65%")
                    with col_t3:
                        co2_val = telemetry_data.get("co2", 0)
                        co2_color = "🔴" if co2_val > 2800 else "🟢"
                        st.metric("Carbon Dioxide (CO2)", f"{co2_val} ppm", delta=f"{co2_color} limit: 2800ppm")
                    with col_t4:
                        nh3_val = telemetry_data.get("nh3", 0)
                        nh3_color = "🔴" if nh3_val > 22 else "🟢"
                        st.metric("Ammonia (NH3)", f"{nh3_val} ppm", delta=f"{nh3_color} limit: 22ppm")
                    with col_t5:
                        light_val = telemetry_data.get("light", 0)
                        st.metric("Light Level", f"{light_val} Lux")

                    # Poultry inventory details for this batch
                    details = get_batch_poultry_details(st.session_state.active_batch)
                    total_animals = details["chicks"] + details["chickens"]
                    st.markdown("### 🐓 Poultry Inventory Details")
                    st.markdown(f"""
                        <div style='display:grid;grid-template-columns:repeat(4, minmax(140px, 1fr));gap:14px;margin-top:18px;'>
                            <div class='metric-card'>
                                <div class='metric-label'>🥚 Eggs</div>
                                <div class='metric-val'>{details['eggs']}</div>
                            </div>
                            <div class='metric-card'>
                                <div class='metric-label'>🐣 Chicks</div>
                                <div class='metric-val'>{details['chicks']}</div>
                            </div>
                            <div class='metric-card'>
                                <div class='metric-label'>🐓 Chickens</div>
                                <div class='metric-val'>{details['chickens']}</div>
                            </div>
                            <div class='metric-card'>
                                <div class='metric-label'>👥 Total Birds</div>
                                <div class='metric-val'>{total_animals}</div>
                            </div>
                        </div>
                    """, unsafe_allow_html=True)

                    isolation_recs = get_isolation_recommendations(telemetry_data)
                    st.markdown("### ⚠️ Isolation Recommendations")
                    for rec in isolation_recs:
                        st.markdown(f"<div style='background:rgba(248,113,113,0.08);border:1px solid rgba(248,113,113,0.22);border-radius:12px;padding:12px 14px;margin-bottom:8px;color:#fee2e2;font-size:0.93rem;'>{rec}</div>", unsafe_allow_html=True)
                else:
                    st.warning("Telemetry details could not be resolved from mock/IPFS gateway.")
            else:
                st.info("ℹ️ No TinyML sensor telemetry logs uploaded for this batch yet.")
                
            # D. Lifecycle Chronological Timeline
            st.write("")
            st.markdown("### 🔗 Blockchain Provenance & Lifecycle Timeline")
            timeline = fetch_lifecycle_timeline(st.session_state.active_batch)
            if not timeline:
                st.info("No timeline events found.")
            else:
                for item in timeline:
                    icon_map = {
                        "Registration": "🐣",
                        "Transfer": "🚚",
                        "HealthAlert": "🩺",
                        "Payout": "💰"
                    }
                    icon = icon_map.get(item["type"], "ℹ️")
                    # Visual block for timeline items
                    with st.expander(f"{icon} {item['title']}"):
                        st.markdown(f"**Transaction Hash**: `{item['tx_hash']}`")
                        st.markdown(item["details"])

    except Exception as e:
        st.error(f"Dashboard Query Failed: {e}")