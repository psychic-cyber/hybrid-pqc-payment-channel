import json
import os
from pathlib import Path
from eth_account import Account
from web3 import Web3
from contracts.deploy_and_settle import GANACHE_URL, compile_contract, sign_settlement_state

GAS_RESULTS_PATH = Path(__file__).parent / "gas_results.json"

DEFAULT_PK_A = "0x4f3edf983ac636a65a842ce7c78d9aa706d3b113bce9c46f30d7d21715b23b1d"
DEFAULT_PK_B = "0x6cbed15c793ce57650b9877cf6fa156fbef513c4e6134f022a85b1ffdd59b2a1"


def run_gas_benchmark() -> dict:
    w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
    if not w3.is_connected():
        raise ConnectionError(f"Could not connect to Ganache at {GANACHE_URL}")

    pk_a = os.getenv("PARTY_A_PK", DEFAULT_PK_A)
    pk_b = os.getenv("PARTY_B_PK", DEFAULT_PK_B)
    acct_a = Account.from_key(pk_a)
    acct_b = Account.from_key(pk_b)

    abi, bytecode = compile_contract()
    factory = w3.eth.contract(abi=abi, bytecode=bytecode)

    deploy_receipt = w3.eth.wait_for_transaction_receipt(
        factory.constructor().transact({"from": acct_a.address})
    )
    contract = w3.eth.contract(address=deploy_receipt.contractAddress, abi=abi)

    channel_id = Web3.keccak(text="sec540-gas-bench-001")
    deposit_wei = w3.to_wei(5, "ether")
    open_receipt = w3.eth.wait_for_transaction_receipt(
        contract.functions.openChannel(channel_id, acct_b.address).transact(
            {"from": acct_a.address, "value": deposit_wei}
        )
    )

    nonce = 1
    bal_a = w3.to_wei(3, "ether")
    bal_b = w3.to_wei(2, "ether")
    sig_a = sign_settlement_state(acct_a, channel_id, nonce, bal_a, bal_b)
    sig_b = sign_settlement_state(acct_b, channel_id, nonce, bal_a, bal_b)

    settle_receipt = w3.eth.wait_for_transaction_receipt(
        contract.functions.settleChannel(channel_id, nonce, bal_a, bal_b, sig_a, sig_b).transact(
            {"from": acct_a.address}
        )
    )

    result = {
        "chain_id": w3.eth.chain_id,
        "contract_address": contract.address,
        "gas_used": {
            "deploy": deploy_receipt.gasUsed,
            "open_channel": open_receipt.gasUsed,
            "settle_channel_ecdsa": settle_receipt.gasUsed,
        },
        "notes": "On-chain settlement uses classical ECDSA ecrecover while ML-DSA hybrid verification runs off-chain.",
    }

    GAS_RESULTS_PATH.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print(f"\nSaved gas benchmark results to {GAS_RESULTS_PATH}")
    return result


if __name__ == "__main__":
    run_gas_benchmark()