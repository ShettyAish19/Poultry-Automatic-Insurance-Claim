"""Batch-to-farmer mapping and known on-chain account labels."""

# Each batch is assigned a unique farmer (Ganache accounts 2, 6–9).
# Supply-chain roles use accounts 3–5 and stay separate from farmers.
BATCH_FARMERS = {
    101: {"name": "Arjun Nair", "address": "0x22d491Bde2303f2f43325b2108D26f1eAbA1e32b"},
    102: {"name": "Priya Sharma", "address": "0x3E5e9111Ae8eB78Fe1CC3bb8915d5D461F3Ef9A9"},
    103: {"name": "Ravi Kumar", "address": "0x28a8746e75304c0780E011BEd21C72cD78cd535E"},
    104: {"name": "Lakshmi Devi", "address": "0xACa94ef8bD5ffEE41947b4585a84BdA5a3d3DA6E"},
    105: {"name": "Mohammed Ali", "address": "0x1dF62f291b2E969fB0849d99D9Ce41e2F137006e"},
}

SUPPLY_CHAIN_ACCOUNTS = {
    "0x90F8bf6A479f320ead074411a4B0e7944Ea8c9C1": "PoultryShield Insurance Co.",
    "0xFFcf8FDEE72ac11b5c542428B35EEF5769C409f0": "AI Oracle Node",
    "0xE11BA2b4D45Eaed5996Cd0823791E0C93114882d": "Processor — SunFresh Foods Ltd.",
    "0xd03ea8624C8C5987235048901fB614fDcA89b117": "Distributor — AgriRoute Logistics",
    "0x95cED938F7991cd0dFcb48F0a06a40FA1aF46EBC": "Retailer — FreshMart Stores",
}


def get_known_accounts():
    accounts = dict(SUPPLY_CHAIN_ACCOUNTS)
    for info in BATCH_FARMERS.values():
        accounts[info["address"]] = f"Farmer — {info['name']}"
    return accounts


def farmer_address_for_batch(batch_id):
    info = BATCH_FARMERS.get(batch_id)
    return info["address"] if info else None


def farmer_name_for_batch(batch_id):
    info = BATCH_FARMERS.get(batch_id)
    return f"Farmer — {info['name']}" if info else None


def batch_for_address(address):
    checksum_addr = address and address.lower()
    for batch_id, info in BATCH_FARMERS.items():
        if info["address"].lower() == checksum_addr:
            return batch_id
    return None
