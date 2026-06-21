# 🐔 Intelligent Poultry Supply Chain & Insurance DApp

An end-to-end decentralized application (DApp) designed to provide transparent tracking for poultry lifecycles (from hatchery to retail) coupled with a automated smart-contract-based insurance system. Utilizing a local TinyML sensor framework, telemetry logs are uploaded immutably to IPFS, and anomalies automatically trigger payouts to farmers on the blockchain.

---

## 🌟 Key Objectives & Features

1. **Transparent Supply Chain Tracking**: Displays the chronological stage journey of chicken batches: `Hatchery ➔ Farm ➔ Processing ➔ Distribution ➔ Retail`.
2. **TinyML Sensor Anomalies (AI Oracle)**: Monitors vital environmental factors (Temperature, Humidity, CO2, Ammonia, Light) directly from edge devices.
3. **Decentralized Storage (IPFS)**: Environment data batches are pinned directly to IPFS (via Pinata API) or fallback to local IPFS mocked storage.
4. **Automated Insurance Payouts**: The smart contract verifies reports from authorized AI Oracles. If an "Outbreak Quarantine" is reported, the insurance claim settles instantly, sending funds to the registered farmer.
5. **Modern Glassmorphic Dashboard**: A sleek, dark dashboard UI built in Streamlit using Outfit fonts, glowing badges, radial gradients, and real-time Ganache blockchain logs.

---

## 🏗️ Architecture Flow

```mermaid
graph TD
    A[IoT Edge Sensors / TinyML Node] -->|HTTP POST Telemetry| B(Flask API Server)
    B -->|Upload logs| C[IPFS / Pinata Cloud]
    C -->|Return CID Hash| B
    B -->|updateHealth batchID, result, age, ipfsCID| D[Ethereum Blockchain / Ganache]
    D -->|HealthAlert / Payout Events| E[Streamlit Dashboard]
    E -->|Reads Batch State & Timelines| D
```

---

## 📁 Repository Structure

```
IDP/
├── Oracle/
│   ├── PoultrySupplyChain.sol  # Solidity smart contract
│   ├── flask_server.py         # Background API server to listen to IoT nodes
│   ├── oracle.py               # Streamlit DApp interface
│   └── test_script.py          # Script simulating edge IoT node telemetry logs
├── mock_ipfs_storage/          # Fallback local IPFS telemetry storage
├── .gitignore                  # Prevents committing secrets (.env) & caches
├── .env                        # Configuration file (Keys, ABI, Addresses)
└── README.md                   # Project Documentation
```

---

## ⚙️ Prerequisites & Setup

### 1. Install Dependencies

Ensure Python 3.8+ is installed. Install the required Python packages:

```bash
pip install streamlit web3 flask requests
```

### 2. Run Local Blockchain

Download and run **Ganache UI** or install `ganache-cli`.
* Ensure Ganache runs on HTTP Provider: `http://127.0.0.1:7545`
* Note down your deployed contract address and private key.

### 3. Deploy Smart Contract

1. Open **Remix IDE** (or your Hardhat/Truffle project).
2. Load [PoultrySupplyChain.sol](file:///c:/Users/Aishwarya/OneDrive/Desktop/5th%20sem/IDP/Oracle/PoultrySupplyChain.sol).
3. Compile the contract using compiler version **0.8.20** or newer. 
   > [!IMPORTANT]
   > Set the compiler **EVM Version** manually to `london` or `paris` under the advanced compiler settings to avoid `PUSH0` opcode exceptions in Ganache.
4. Select environment **Dev - Ganache Provider** (pointing to `http://127.0.0.1:7545`).
5. Deploy the contract by funding the constructor with some Ether (this acts as the insurance pool, e.g., 5-10 ETH).

### 4. Configure Environment Secrets

Create a `.env` file in the project root to securely store API keys and network addresses:

```env
# Pinata IPFS keys (for uploading telemetry)
PINATA_API_KEY=your_pinata_api_key
PINATA_SECRET_KEY=your_pinata_secret_key

# Ganache Account Config
PRIVATE_KEY_INPUT=0xYourGanachePrivateKeyGoesHere
CONTRACT_ADDRESS=0xYourDeployedContractAddressGoesHere
```

---

## 🚀 Running the Project

### Step 1: Start the Dashboard and API Server
Run the Streamlit application from the root directory:

```bash
streamlit run Oracle/oracle.py
```
* The **Flask Server** automatically starts in a background thread on `http://127.0.0.1:5000`.
* Open your browser and navigate to `http://localhost:8501`.

### Step 2: Query a Batch
1. Open the dashboard. By default, it will be on a welcome screen.
2. Input your Batch ID (e.g. `101`) in the controls column and click **Fetch Batch Data**.
3. If the batch is not registered yet, you will see a notice to register it on-chain in Remix first.

### Step 3: Simulate IoT Telemetry Uplink
Execute the mock python test script to simulate IoT devices sending telemetry data to the Flask server:

```bash
python Oracle/test_script.py
```
Upon script completion, you will see:
* The telemetry uploaded to Pinata or mocked locally.
* A signed transaction broadcasted to Ganache updating batch health status on-chain.
* Refresh the Streamlit dashboard to watch the health classification indicators update and view the new logs in the **Real-time Payout Logs** or the **Blockchain Provenance Timeline**.

---

## 🛡️ License & Disclaimers
This project is developed for educational and experimental purposes. Never deploy private keys containing real mainnet assets to version control systems like GitHub.
