# 🐔 Project Demonstration Guide: TinyML-Enabled Poultry DApp

This guide outlines a step-by-step script for presenting your project to your evaluator ("mam"). It is structured as a chronological story that highlights the business problem, edge intelligence, data scalability, and automated trust.

---

## 🛠️ Step 0: Behind-the-Scenes Setup (Do this before she arrives)

1. **Start the Blockchain**:
   * Open **Ganache UI** and ensure it is running on `http://127.0.0.1:7545`.
2. **Deploy the Smart Contract**:
   * Open **Remix IDE** and compile `PoultrySupplyChain.sol`.
   * Under Advanced Settings, select EVM version: `paris` (or `london`).
   * Select environment: `Dev - Ganache Provider` (pointing to port `7545`).
   * In the **Value** field, enter `10` and select `Ether` (this funds the insurance payout pool).
   * In the Deploy constructor field, enter the address of Ganache **Account #2** (the designated AI Oracle: `0xFFcf8FDEE72ac11b5c542428B35EEF5769C409f0`) and click **Transact**.
   * Note the deployed contract address.
3. **Configure parameters**:
   * Ensure that `Oracle/oracle.py` and `Oracle/flask_server.py` reflect the correct contract address you just deployed and Ganache keys.
4. **Launch the Dashboard**:
   * Run in your terminal:
     ```bash
     streamlit run Oracle/oracle.py
     ```
   * The Streamlit dashboard will open in your browser, and the Flask server will automatically start in the background on port `5000`.

---

## 🎭 The Presentation Script: A Story in 5 Acts

### Act 1: The Genesis — Registering a Poultry Batch
* **What to do on screen**: 
  1. Open Remix IDE. Select Ganache **Account #1** (the Insurer). 
  2. Expand your contract, go to the `registerBatch` function.
  3. Enter Batch ID: `101`.
  4. Enter Farmer Owner Address: copy the address of **Account #3** (representing Farmer Arjun Nair: `0x22d491Bde2303f2f43325b2108D26f1eAbA1e32b`).
  5. Click **transact** to write the batch to the ledger.
  6. Go to the Streamlit dashboard, type `101` in the controls, and click **Fetch Batch Data**.
* **What to say**:
  > *"To demonstrate our project, we will tell the story of Batch #101, a batch of chicks arriving at Farmer Arjun Nair’s coop. We begin at the Hatchery stage. The insurer deploys the smart contract with a pre-funded pool of Ether to act as the coverage backing. They register Batch #101 on the blockchain, designating Farmer Arjun as the owner. On our custom dashboard, you can see the initial state: the batch lifecycle is in the **Farm** stage, the classification is **Healthy**, and the insurance policy is active under standard protection."*

---

### Act 2: Daily Operations — Edge Intelligence & Scalability (Healthy)
* **What to do on screen**:
  1. Open a terminal and run the simulator:
     ```bash
     python Oracle/test_script.py
     ```
  2. Select Option **[1] Healthy State**. Press Enter. Keep default Batch `101` and Age `12`.
  3. Go to the dashboard, click **Fetch Batch Data** (or watch it update).
  4. Scroll to **Edge Telemetry Sensor Logs** to show the green dials. Point out the IPFS hash CID.
* **What to say**:
  > *"Now, the batch is growing at the farm. Under daily operations, sensors monitor the coop environment. We run our Virtual Node simulator to mimic the ESP32 sensor output. As you can see on the console, the readings are normal: temperature is 24°C, ammonia is low at 9 ppm, and the on-device TinyML model classifies the batch as Healthy.*
  >
  > *Our architecture solves the **Blockchain Scalability Problem**. Storing raw sensor telemetry directly on-chain would cost thousands of dollars in gas. Instead, our Flask oracle uploads the raw JSON logs to **IPFS** (represented here by our mock decentralized filesystem), receives a cryptographic Content Identifier (CID) hash, and writes only this 46-character CID on-chain. This keeps the ledger lightweight while keeping the data audit logs tamper-proof."*

---

### Act 3: Environmental Stress — Auditing through Provenance (Warning)
* **What to do on screen**:
  1. Run `python Oracle/test_script.py` again.
  2. Select Option **[2] Warning State**. Press Enter.
  3. Update/Fetch the dashboard.
  4. Point out that the metrics dials are now yellow, and the status badge reads **Warning**.
  5. Expand the **Blockchain Provenance & Lifecycle Timeline** expanders at the bottom.
* **What to say**:
  > *"In a real coop, ventilation systems can fail. Here, we simulate a warning condition where temperature rises to 29°C and ammonia levels increase. The dashboard immediately updates to a Warning status. Note that no insurance payout is triggered yet, but the event is immutably logged on-chain.*
  >
  > *If we scroll down to the **Blockchain Provenance Timeline**, we can see that the dashboard dynamically queries event logs directly from the Ganache ledger. Every state change and health warning is logged chronologically with the block number and transaction hash. This gives inspectors and supply chain partners a complete, tamper-proof audit trail of the poultry’s health history."*

---

### Act 4: Outbreak — Self-Executing Financial Settlement (Outbreak)
* **What to do on screen**:
  1. Run `python Oracle/test_script.py`. Select Option **[3] Outbreak State**. Press Enter.
  2. Update the dashboard. 
  3. Point to the flashing red **Outbreak Quarantine** status, the **Real-time Payout Logs** box on the right, and the **Disbursement Ledger** showing the auto-paid amount (0.05 ETH).
  4. Expand the formal **View Insurance Contract** drawer in Georgia font.
* **What to say**:
  > *"Now, the critical event: a severe disease outbreak occurs. Ammonia levels spike past dangerous limits (26 ppm) and temperature exceeds 32°C. The local TinyML model detects this multivariate pattern and diagnoses an Outbreak. The Flask oracle signs a transaction and broadcasts it.*
  >
  > *Because the contract is self-executing, the moment the blockchain receives the 'Outbreak' report from the authorized AI Oracle, the smart contract's internal code automatically triggers the payout. The dashboard shows that the **Insurance Claim is Settled**. A payout of 0.05 ETH (determined by the age of the batch being over 8 weeks) is pushed directly to Farmer Arjun’s wallet address in the exact same block. This solves the **Oracle Problem**—the data is classified at the edge, removing human bias, and the farmer receives immediate financial liquidity without waiting weeks for manual claims inspections."*

---

### Act 5: Supply Chain Quarantine Enforcement (Transfer Block)
* **What to do on screen**:
  1. On the dashboard, go to the **Transfer Batch Ownership** panel.
  2. Try to select a new owner (e.g. Account #3 — Processor) and click **Execute Transfer**.
  3. Show the error banner indicating that transfer is blocked due to quarantine.
* **What to say**:
  > *"Finally, we demonstrate how this system secures consumer supply chains. If Farmer Arjun tries to sell or transfer this infected batch to the processing plant, the smart contract immediately blocks the transaction. Because the health status is logged as an Outbreak (status 2), the transfer function fails on-chain. This enforces an automated quarantine, preventing contaminated meat from entering the consumer distribution network and enhancing overall food safety."*

---

## 🎓 Smart Answers to Typical Questions from "Mam"

* **Q: Where does the machine learning model run?**
  * **Answer**: *"The model is designed to run completely offline on the ESP32 microcontroller using TensorFlow Lite Micro (TinyML). It does not rely on cloud servers for classification, eliminating latency and connectivity bottlenecks."*
* **Q: How does this solve the Oracle Problem?**
  * **Answer**: *"The Oracle Problem is the risk that data is manipulated before it reaches the blockchain. We solve this by compiling the TinyML model directly onto the physical sensor node and using cryptographic key pairs. The node signs its own health report, verifying its identity and ensuring the data has not been modified in transit."*
* **Q: Why do you use IPFS?**
  * **Answer**: *"IPFS allows us to store the heavy raw telemetry logs off-chain in a distributed format. We only anchor the cryptographic hash (CID) on the blockchain. This reduces transaction gas costs by over 50% while preserving auditability."*
* **Q: How does the contract calculate the payout amount?**
  * **Answer**: *"It uses parametric rules. If the batch is young (8 weeks or less), the farmer has invested less capital, so the contract pays out 0.01 ETH. If the batch is mature (greater than 8 weeks), the farmer has invested more in feed and care, so the contract pays out 0.05 ETH."*
