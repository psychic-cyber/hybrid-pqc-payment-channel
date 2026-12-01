from pathlib import Path
from eth_account import Account
from eth_account.messages import encode_defunct
from solcx import compile_standard, install_solc
from web3 import Web3

GANACHE_URL = "http://127.0.0.1:8545"
SOLC_VERSION = "0.8.20"
CONTRACT_PATH = Path(__file__).parent / "PaymentChannelSettlement.sol"


def compile_contract() -> tuple[list, str]:
    install_solc(SOLC_VERSION, show_progress=False)
    source_code = CONTRACT_PATH.read_text(encoding="utf-8")

    compiled = compile_standard(
        {
            "language": "Solidity",
            "sources": {"PaymentChannelSettlement.sol": {"content": source_code}},
            "settings": {
                "outputSelection": {
                    "*": {
                        "*": ["abi", "evm.bytecode.object"],
                    }
                }
            },
        },
        solc_version=SOLC_VERSION,
    )

    contract_data = compiled["contracts"]["PaymentChannelSettlement.sol"]["PaymentChannelSettlement"]
    return contract_data["abi"], contract_data["evm"]["bytecode"]["object"]


def sign_settlement_state(
    acct: Account,
    channel_id: bytes,
    nonce: int,
    balance_a: int,
    balance_b: int,
) -> bytes:
    state_hash = Web3.solidity_keccak(
        ["bytes32", "uint256", "uint256", "uint256"],
        [channel_id, nonce, balance_a, balance_b],
    )
    msg = encode_defunct(primitive=state_hash)
    signed = acct.sign_message(msg)
    return bytes(signed.signature)


def run_settlement_test() -> None:
    w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
    if not w3.is_connected():
        raise ConnectionError(
            f"Could not connect to Ganache at {GANACHE_URL}. Start Ganache first (e.g., `ganache` or `npx ganache`)."
        )

    abi, bytecode = compile_contract()

    # Use first 3 Ganache accounts: deployer/partyA, partyB, third account for signing
    acct_a = Account.from_key(
        "0x4f3edf983ac636a65a842ce7c78d9aa706d3b113bce9c46f30d7d21715b23b1d"
    ) if len(w3.eth.accounts) == 0 else None

    if len(w3.eth.accounts) < 2:
        raise RuntimeError("Need at least 2 unlocked accounts in Ganache.")

    party_a = w3.eth.accounts[0]
    party_b = w3.eth.accounts[1]

    # Note: In local Ganache with default mnemonic, account[0] & account[1] private keys
    # can be passed via env or derived; here we demonstrate signing with ephemeral/local signers
    # matched to party_a/party_b if using Account.create() for off-chain demo, or use party_a directly.
    # For real ecrecover match on-chain, sign with the private keys corresponding to party_a and party_b.
    print(f"Connected to Ganache | Chain ID: {w3.eth.chain_id}")
    print(f"Party A: {party_a} | Balance: {w3.from_wei(w3.eth.get_balance(party_a), 'ether')} ETH")
    print(f"Party B: {party_b} | Balance: {w3.from_wei(w3.eth.get_balance(party_b), 'ether')} ETH")

    factory = w3.eth.contract(abi=abi, bytecode=bytecode)
    deploy_tx = factory.constructor().transact({"from": party_a})
    deploy_receipt = w3.eth.wait_for_transaction_receipt(deploy_tx)
    contract = w3.eth.contract(address=deploy_receipt.contractAddress, abi=abi)
    print(f"Contract deployed at: {contract.address} | Gas used: {deploy_receipt.gasUsed}")

    channel_id = Web3.keccak(text="sec540-channel-001")
    deposit_wei = w3.to_wei(10, "ether")

    open_tx = contract.functions.openChannel(channel_id, party_b).transact(
        {"from": party_a, "value": deposit_wei}
    )
    open_receipt = w3.eth.wait_for_transaction_receipt(open_tx)
    print(f"Channel opened | Gas used: {open_receipt.gasUsed}")

    # Sign final off-chain state (nonce=2, balanceA=6 ETH, balanceB=4 ETH)
    # Using local signers bound to party_a and party_b requires their private keys:
    # Set PARTY_A_PK and PARTY_B_PK environment variables if using custom/Ganache keys.
    import os

    pk_a = os.getenv("PARTY_A_PK")
    pk_b = os.getenv("PARTY_B_PK")

    if not pk_a or not pk_b:
        print("Set PARTY_A_PK and PARTY_B_PK env vars to test on-chain ecrecover settlement.")
        return

    signer_a = Account.from_key(pk_a)
    signer_b = Account.from_key(pk_b)
    assert signer_a.address.lower() == party_a.lower(), "PARTY_A_PK does not match accounts[0]"
    assert signer_b.address.lower() == party_b.lower(), "PARTY_B_PK does not match accounts[1]"

    final_nonce = 2
    bal_a = w3.to_wei(6, "ether")
    bal_b = w3.to_wei(4, "ether")

    sig_a = sign_settlement_state(signer_a, channel_id, final_nonce, bal_a, bal_b)
    sig_b = sign_settlement_state(signer_b, channel_id, final_nonce, bal_a, bal_b)

    settle_tx = contract.functions.settleChannel(
        channel_id, final_nonce, bal_a, bal_b, sig_a, sig_b
    ).transact({"from": party_a})
    settle_receipt = w3.eth.wait_for_transaction_receipt(settle_tx)

    print(f"Channel settled! | Gas used: {settle_receipt.gasUsed}")
    print(f"Party A balance after settlement: {w3.from_wei(w3.eth.get_balance(party_a), 'ether')} ETH")
    print(f"Party B balance after settlement: {w3.from_wei(w3.eth.get_balance(party_b), 'ether')} ETH")


if __name__ == "__main__":
    run_settlement_test()