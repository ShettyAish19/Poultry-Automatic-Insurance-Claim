import os
import re
import json
import solcx
from web3 import Web3

# 1. Install solc 0.8.19
print("Installing Solidity compiler v0.8.19...")
solcx.install_solc("0.8.19")
solcx.set_solc_version("0.8.19")

# 2. Compile PoultrySupplyChain.sol
print("Compiling PoultrySupplyChain.sol...")
contract_path = os.path.join("Oracle", "PoultrySupplyChain.sol")
compiled_sol = solcx.compile_files(
    [contract_path],
    output_values=["abi", "bin"],
    solc_version="0.8.19"
)

# Extract ABI and bytecode
contract_interface = None
for key in compiled_sol.keys():
    if key.endswith("PoultrySupplyChain"):
        contract_interface = compiled_sol[key]
        break
if contract_interface is None:
    raise ValueError(f"Could not find PoultrySupplyChain in compiled targets: {list(compiled_sol.keys())}")
abi = contract_interface['abi']
bytecode = contract_interface['bin']

# 3. Connect to Ganache
GANACHE_URL = "http://127.0.0.1:7545"
w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
if not w3.is_connected():
    print("Error: Cannot connect to Ganache on 127.0.0.1:7545!")
    exit(1)

# Deployer accounts (using Ganache CLI defaults)
deployer_private_key = "0x4f3edf983ac636a65a842ce7c78d9aa706d3b113bce9c46f30d7d21715b23b1d"
deployer_account = w3.eth.account.from_key(deployer_private_key)

oracle_address = "0xFFcf8FDEE72ac11b5c542428B35EEF5769C409f0" # Account 1

# 4. Deploy Contract
print(f"Deploying contract from {deployer_account.address}...")
contract_factory = w3.eth.contract(abi=abi, bytecode=bytecode)

# Build transaction
nonce = w3.eth.get_transaction_count(deployer_account.address)
tx = contract_factory.constructor(oracle_address).build_transaction({
    'from': deployer_account.address,
    'nonce': nonce,
    'gas': 3000000,
    'gasPrice': w3.eth.gas_price if hasattr(w3.eth, 'gas_price') else w3.to_wei('1', 'gwei'),
    'value': w3.to_wei(10, 'ether') # 10 ETH for insurance pool
})

# Sign and send transaction
signed_tx = w3.eth.account.sign_transaction(tx, private_key=deployer_private_key)
tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
tx_receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

contract_address = tx_receipt.contractAddress
print(f"Contract deployed at: {contract_address}")

# 5. Update oracle.py and flask_server.py
def update_contract_address(file_path, new_address):
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()
    
    # Use regex to find and replace CONTRACT_ADDRESS line
    match_pattern = r'CONTRACT_ADDRESS\s*=\s*(?:w3\.to_checksum_address\()?["\'][0-9a-fA-FcxX]+["\']\)?'
    replacement = f'CONTRACT_ADDRESS = w3.to_checksum_address("{new_address}")'
    
    new_content = re.sub(match_pattern, replacement, content)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(new_content)
    print(f"Updated {file_path}")

update_contract_address(os.path.join("Oracle", "oracle.py"), contract_address)
update_contract_address(os.path.join("Oracle", "flask_server.py"), contract_address)
print("Contract deployment and config update complete!")
