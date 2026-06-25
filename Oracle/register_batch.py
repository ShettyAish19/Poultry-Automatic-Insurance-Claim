import os
import re
import sys
from web3 import Web3

sys.path.insert(0, os.path.dirname(__file__))
from farmer_registry import BATCH_FARMERS, farmer_address_for_batch

GANACHE_URL = "http://127.0.0.1:7545"
w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
if not w3.is_connected():
    print("Cannot connect to Ganache!")
    exit(1)

CONTRACT_ADDRESS = None
with open(os.path.join("Oracle", "oracle.py"), "r", encoding="utf-8") as f:
    content = f.read()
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
insurer_address = w3.to_checksum_address(w3.eth.accounts[0])

batch_id = 101
farmer_address = w3.to_checksum_address(farmer_address_for_batch(batch_id))
farmer_name = BATCH_FARMERS[batch_id]["name"]

batch_info = contract.functions.batches(batch_id).call()
if batch_info[6]:
    print(f"Batch {batch_id} already registered.")
else:
    print(f"Registering Batch {batch_id} for Farmer {farmer_name} ({farmer_address})...")
    tx = contract.functions.registerBatch(batch_id, farmer_address).build_transaction({
        'from': insurer_address,
        'nonce': w3.eth.get_transaction_count(insurer_address),
        'gas': 200000,
        'gasPrice': w3.eth.gas_price,
        'chainId': w3.eth.chain_id,
    })
    tx_hash = w3.eth.send_transaction(tx)
    w3.eth.wait_for_transaction_receipt(tx_hash)
    print(f"Batch {batch_id} successfully registered on-chain!")
