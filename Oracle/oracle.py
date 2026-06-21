import streamlit as st
from web3 import Web3
from flask import Flask, request, jsonify
import threading
import json
import os
import hashlib
import time
import requests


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
                "details": f"Registered Farmer Owner: `{b[1]}`\n\nInitial stage: `Farm`"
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
                    "details": f"**From**: `{e.args.from_}`\n\n**To**: `{e.args.to}`"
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

# --- 1. BLOCKCHAIN CONFIGURATION ---
GANACHE_URL = "http://127.0.0.1:7545" 
w3 = Web3(Web3.HTTPProvider(GANACHE_URL))

if w3.is_connected():
    print("✅ Python is successfully connected to Ganache!")
else:
    print("❌ Python CANNOT connect to Ganache. Check port 7545!")

# --- MANDATORY CONFIGURATION ---
# 1. Paste ONLY your Private Key from Ganache (Account #2)
PRIVATE_KEY_INPUT = "0x4ef59f9849522668b1e46e2da173f0f21e0902919a9dd0602df016b3910a4b82"

# 2. Automatically derive the correct Checksum Address from the Key
# This prevents the "checksum address" error entirely
oracle_account = w3.eth.account.from_key(PRIVATE_KEY_INPUT)
ORACLE_ADDRESS = oracle_account.address
ORACLE_PRIVATE_KEY = PRIVATE_KEY_INPUT

# 3. Paste your Contract Address from Remix
# IMPORTANT: Ensure this is the address from the NEWEST deployment
CONTRACT_ADDRESS = w3.to_checksum_address("0x42eDaB21075DB9C5d3d8989ECF9409Dc65d0b115")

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
                print(f"✅ Real IPFS Upload success. CID: {cid}")
                return cid
        except Exception as e:
            print(f"⚠️ Real IPFS Upload failed (falling back to mock): {e}")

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
        
    print(f"📁 Local Mock IPFS upload saved: {local_path} (CID: {mock_cid})")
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
        background: rgba(30, 41, 59, 0.3) !important;
        color: #64748b !important;
        border: 1px solid rgba(255, 255, 255, 0.05) !important;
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
        
        # Filter if a batch is actively loaded
        if st.session_state.active_batch is not None:
            events = [e for e in all_events if e.args.batchID == st.session_state.active_batch]
            batch_label = f" for Batch {st.session_state.active_batch}"
        else:
            events = all_events
            batch_label = " (Global History)"
            
        if not events:
            st.info(f"No insurance payouts recorded on the blockchain yet{batch_label}.")
        else:
            for e in events:
                st.markdown(f"""
                <div class='payout-log-box'>
                    <span style='color: #a5b4fc; font-weight: bold;'>💰 Payout Settled</span><br>
                    Batch ID: <b>{e.args.batchID}</b> | farmer: <code style='color: #c7d2fe;'>{e.args.farmer[:10]}...{e.args.farmer[-6:]}</code><br>
                    Amount disbursed: <span style='color: #6ee7b7; font-weight: bold;'>{w3.from_wei(e.args.amount, 'ether')} ETH</span>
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
            
            # A. Visual supply chain timeline path
            stage_names = ["Hatchery", "Farm", "Processing", "Distribution", "Retail"]
            current_stage_idx = b[3] # currentStage enum
            
            st.write("")
            st.markdown("#### 🚚 Supply Chain Journey Progress")
            cols = st.columns(len(stage_names))
            for i, name in enumerate(stage_names):
                with cols[i]:
                    if i == current_stage_idx:
                        st.markdown(f"<div class='stage-item stage-item-current'>📍 {name}</div>", unsafe_allow_html=True)
                    elif i < current_stage_idx:
                        st.markdown(f"<div class='stage-item stage-item-completed'>✅ {name}</div>", unsafe_allow_html=True)
                    else:
                        st.markdown(f"<div class='stage-item stage-item-pending'>⏳ {name}</div>", unsafe_allow_html=True)
            
            st.write("")
            st.write("")
            
            # B. Batch State Metadata Cards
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
                
            # C. Detailed Telemetry logs (Gauges/dials)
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