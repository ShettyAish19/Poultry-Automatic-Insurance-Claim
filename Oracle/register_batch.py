import os
import json
from web3 import Web3

GANACHE_URL = "http://127.0.0.1:7545"
w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
if not w3.is_connected():
    print("Cannot connect to Ganache!")
    exit(1)

# Contract details
CONTRACT_ADDRESS = None
with open(os.path.join("Oracle", "oracle.py"), "r", encoding="utf-8") as f:
    content = f.read()
import re
match = re.search(r'CONTRACT_ADDRESS\s*=\s*w3\.to_checksum_address\(["\']([0-9a-fA-FcxX]+)["\']\)', content)
if match:
    CONTRACT_ADDRESS = w3.to_checksum_address(match.group(1))

print(f"Using Contract Address: {CONTRACT_ADDRESS}")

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

insurer_private_key = "0x4f3edf983ac636a65a842ce7c78d9aa706d3b113bce9c46f30d7d21715b23b1d"
insurer_account = w3.eth.account.from_key(insurer_private_key)

batch_id = 101
farmer_address = "0x22d491Bde2303f2f43325b2108D26f1eAbA1e32b"

# Check if batch already exists
batch_info = contract.functions.batches(batch_id).call()
if batch_info[6]: # exists field
    print(f"Batch {batch_id} already registered.")
else:
    print(f"Registering Batch {batch_id} for Farmer {farmer_address}...")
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
    print(f"Batch {batch_id} successfully registered on-chain!")
