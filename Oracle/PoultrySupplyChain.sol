// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract PoultrySupplyChain {
    address public insurer;
    address public aiOracle;

    enum Stage { Hatchery, Farm, Processing, Distribution, Retail }

    struct Batch {
        uint256 batchID;
        address currentOwner;
        uint256 ageWeeks;
        Stage currentStage;
        uint8 healthStatus; // 0=Healthy, 1=Warning, 2=Outbreak
        bool claimProcessed;
        bool exists; 
        string ipfsCID;
    }

    mapping(uint256 => Batch) public batches;

    event HealthAlert(uint256 batchID, uint8 status);
    event Transfered(uint256 batchID, address from, address to, Stage stage);
    event Payout(uint256 batchID, address farmer, uint256 amount);

    modifier onlyInsurer() {
        require(msg.sender == insurer, "Not authorized: Only Insurer");
        _;
    }

    modifier onlyOracle() {
        require(msg.sender == aiOracle, "Not authorized: Only AI Oracle");
        _;
    }

    constructor(address _aiOracle) payable {
        insurer = msg.sender;
        aiOracle = _aiOracle;
    }

    function registerBatch(uint256 _batchID, address _farmer) public onlyInsurer {
        require(!batches[_batchID].exists, "Batch already exists");
        require(_farmer != address(0), "Invalid farmer address");
        
        batches[_batchID] = Batch({
            batchID: _batchID,
            currentOwner: _farmer,
            ageWeeks: 1,
            currentStage: Stage.Farm,
            healthStatus: 0,
            claimProcessed: false,
            exists: true,
            ipfsCID: ""
        });
    }

    function updateHealth(uint256 _batchID, uint8 _aiResult, uint256 _age, string memory _ipfsCID) public onlyOracle {
        require(batches[_batchID].exists, "Batch does not exist");
        require(_aiResult <= 2, "Invalid status");
        
        Batch storage b = batches[_batchID];
        b.ageWeeks = _age;
        b.healthStatus = _aiResult;
        b.ipfsCID = _ipfsCID;

        if (_aiResult == 2) {
            triggerInsurance(_batchID);
        }
        emit HealthAlert(_batchID, _aiResult);
    }

    // --- FIX: Using .call() for better compatibility and Reentrancy protection ---
    function triggerInsurance(uint256 _batchID) internal {
        Batch storage b = batches[_batchID];
        
        require(b.exists, "Batch missing");
        require(!b.claimProcessed, "Claim already paid");

        b.claimProcessed = true; // Effects first (CEI Pattern)
        
        uint256 payoutAmount = (b.ageWeeks > 8) ? 0.05 ether : 0.01 ether;
        require(address(this).balance >= payoutAmount, "Insufficient funds");

        // Use .call instead of .transfer
        (bool success, ) = payable(b.currentOwner).call{value: payoutAmount}("");
        require(success, "Transfer failed");
        
        emit Payout(_batchID, b.currentOwner, payoutAmount);
    }

    function withdrawExcess() public onlyInsurer {
        uint256 balance = address(this).balance;
        (bool success, ) = payable(insurer).call{value: balance}("");
        require(success, "Withdraw failed");
    }

    function transferBatch(uint256 _batchID, address _newOwner, Stage _nextStage) public {
        Batch storage b = batches[_batchID];
        require(b.exists, "Batch missing");
        require(msg.sender == b.currentOwner, "Not owner");
        require(b.healthStatus < 2, "Outbreak: Quarantine");

        address oldOwner = b.currentOwner;
        b.currentOwner = _newOwner;
        b.currentStage = _nextStage;

        emit Transfered(_batchID, oldOwner, _newOwner, _nextStage);
    }

    receive() external payable {}
}