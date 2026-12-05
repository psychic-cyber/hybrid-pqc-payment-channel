# 🔐 Hybrid PQC Payment Channel

**Hybrid Post-Quantum Digital Signatures and Cryptographic Security Analysis for Layer-2 Blockchain Payment Channels.**

Hybrid PQC Payment Channel is a research prototype developed for **Cryptography and Blockchain Applications (KFUPM)**. It investigates combining classical **ECDSA (`secp256k1`)** and post-quantum **ML-DSA [NIST FIPS 204 / CRYSTALS-Dilithium (`ML-DSA-44` / `ML-DSA-65` / `ML-DSA-87`)]** signatures in two-party Layer-2 payment channels, demonstrating ECDSA nonce-reuse private-key recovery, RFC 6979 deterministic-nonce mitigation, and independent hybrid-signature authentication, and benchmarking off-chain cryptographic latency/signature sizes alongside on-chain Ethereum settlement gas on **Ganache**.

## 🎯 Problem Statement

Why this project was built:

* **Quantum Threat to Classical Signatures:** Layer-2 payment channels and blockchain accounts relying solely on classical `secp256k1` ECDSA face long-term quantum cryptanalytic risk (Shor's algorithm).

* **PQC Footprint & Performance Overhead:** Post-quantum signatures such as ML-DSA introduce significantly larger byte sizes and higher signing/verification latency than classical ECDSA, making naive on-chain verification on every state update costly.

* **Nonce-Reuse Vulnerability:** Reusing an ephemeral nonce `k` in classical ECDSA leaks the signer's private key algebraically, motivating deterministic nonce generation (**RFC 6979**). Hybrid ECDSA + ML-DSA verification addresses a separate authentication and post-quantum migration objective; it does not itself prevent nonce reuse.

## ✨ Key Features & Final Prototype

What the completed prototype delivers:

* **Off-Chain Hybrid State Channel Engine**

  * Two-party payment channel (`sec540-channel-001`) with Party A and Party B balances

  * Supports `classical` (ECDSA RFC 6979), `ml_dsa` (`ML-DSA-44`), and `hybrid` (`ECDSA + ML-DSA-44`) signing modes

  * Monotonic sequence number enforcement, live `state_hash` computation, balance validation, and session reset

* **ECDSA Nonce-Reuse Attack & Defense Demo**

  * Demonstrates algebraic private-key recovery when two signatures share the same nonce `k`

  * Verifies deterministic nonce protection via **RFC 6979**

  * Validates **Hybrid** signature integrity across state transitions

* **On-Chain Settlement Contract & Ganache Telemetry**

  * Solidity settlement contract deployed and tested against a deterministic local **Ganache** RPC (`127.0.0.1:8545`)

  * Measures real gas consumption for contract deployment, channel opening, and channel settlement

* **Cryptographic & Gas Benchmarking**

  * Benchmarks signature sizes (bytes) and sign/verify latency (`mean_ms`) across `ECDSA secp256k1`, `ML-DSA-44`, `ML-DSA-44 (hybrid)`, `ML-DSA-65`, and `ML-DSA-87`

  * Exports structured telemetry to `benchmarks/results.json` and `benchmarks/gas_results.json`

* **Interactive Cryptography Workbench (Web UI)**

  * Matte charcoal/slate research dashboard built with Flask

  * Live Ganache connection indicator, off-chain state signer, signed state transition ledger, interactive SVG latency and gas charts with hover tooltips, and live nonce-reuse attack console

## ⚙️ How It Works

Prototype execution workflows (off-chain channel updates and on-chain settlement are separate demonstration paths):

1. **Channel Initialization & Off-Chain Updates:** Party A and Party B start with initial channel balances and sequence `#0`. When a payment is initiated (`A -> B` or `B -> A`), the channel validates balances, increments the sequence number, computes the state hash, signs the state according to the selected mode (`classical`, `ml_dsa`, or `hybrid`), verifies signatures, and records the transition in the session ledger.

2. **Cryptanalysis Demonstration:** The nonce-reuse module generates signatures under a reused nonce to recover the private key mathematically, then contrasts that failure mode against RFC 6979 deterministic nonces and hybrid verification.

3. **Off-Chain vs. On-Chain Separation:** Heavy PQC signature generation and verification occur off-chain during channel updates. A separate Web3.py script deploys, opens, and settles a Solidity payment channel on Ganache using Ethereum-compatible ECDSA signatures. The canonical JSON/SHA-256 off-chain state and the ABI-packed Keccak-256 Ethereum settlement state are distinct formats; the prototype does not directly submit its hybrid signature bundle to the contract.

4. **Telemetry & Visualization:** Benchmark runners write empirical latency, byte size, and gas results to JSON files under `benchmarks/`, which the Flask backend serves to the browser dashboard for inspection and comparison.

## 🏗 Architecture

```
Browser UI (web/templates + web/static)
       │
       ▼
Flask API & Workbench (web/app.py)
       ├──► Hybrid Crypto & Payment Channel Engine (src/crypto/)
       ├──► Nonce-Reuse Attack & Defense Demo (attacks/)
       └──► Reads benchmark JSON / chart (benchmarks/)

Separate on-chain execution path (not a Flask settlement endpoint):
Deployment / gas scripts (contracts/deploy_and_settle.py,
benchmarks/gas_benchmark.py)
       │
       ▼
Web3.py ──► Solidity Settlement Contract ──► Ganache (:8545)

Off-chain hybrid verification: ECDSA AND ML-DSA.
On-chain settlement verification: Ethereum ECDSA only.

```

## 🛠 Technology Stack

* **Language & Runtime:** Python 3.x (`.venv` virtual environment)

* **Web Framework:** Flask

* **Cryptography:** `cryptography`, `dilithium-py` (ML-DSA), classical `secp256k1` ECDSA

* **Blockchain / EVM:** Web3.py, Solidity settlement contract, Ganache (`--deterministic` on port `8545`)

* **Frontend:** HTML5, CSS3, Vanilla JavaScript, inline SVG charts

## 📂 Project Structure

```
hybrid-pqc-payment-channel/
├── attacks/            # ECDSA nonce-reuse exploit and defense demos
├── benchmarks/         # Benchmark scripts, charts, results.json, gas_results.json
├── contracts/          # Solidity settlement contract and deployment/settlement scripts
├── src/                # Hybrid crypto engine and two-party payment channel logic
├── web/                # Flask app, HTML templates, CSS, and JS dashboard
├── requirements.txt    # Python dependencies
└── README.md

```

## 🚀 Installation & Running (Linux & Windows)

### Prerequisites (Both Linux & Windows)

* **Python 3.10+** (verified with Python 3.14) and `pip`

* **Node.js & npm** (LTS recommended — required to install and run `ganache`)

### 1. Clone Repository & Create Python Virtual Environment

#### Linux (Bash / EndeavourOS / Ubuntu)

```
git clone https://github.com/psychic-cyber/hybrid-pqc-payment-channel.git
cd hybrid-pqc-payment-channel
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

```

#### Windows (PowerShell)

```
git clone https://github.com/psychic-cyber/hybrid-pqc-payment-channel.git
cd hybrid-pqc-payment-channel
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

```

*(If PowerShell blocks script execution, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` first.)*

### 2. First-Time Installation of Ganache

#### Linux

Install Node.js and npm if not already installed, then install Ganache globally (or run directly via `npx ganache` which downloads/executes it):

```
# Example for Arch / EndeavourOS:
sudo pacman -S nodejs npm

# Example for Ubuntu / Debian:
# sudo apt update && sudo apt install -y nodejs npm

# Install Ganache globally so `ganache` / `npx ganache` is ready
npm install -g ganache
ganache --version

```

#### Windows (PowerShell)

1. Install **Node.js LTS** from `https://nodejs.org/` (or via `winget install OpenJS.NodeJS.LTS`), then reopen PowerShell.

2. Install Ganache:

```
npm install -g ganache
ganache --version

```

### 3. Start Ganache (Terminal 1)

Run Ganache deterministically on port `8545` in its own terminal window:

#### Linux

```
cd hybrid-pqc-payment-channel
npx ganache --port 8545 --deterministic

```

#### Windows (PowerShell)

```
cd hybrid-pqc-payment-channel
npx ganache --port 8545 --deterministic

```

### 4. Start the Flask Web Application (Terminal 2)

With Ganache running, open a second terminal in the project root, activate `.venv`, and start the Flask app:

#### Linux

```
cd hybrid-pqc-payment-channel
source .venv/bin/activate
python -m web.app

```

#### Windows (PowerShell)

```
cd hybrid-pqc-payment-channel
.\.venv\Scripts\Activate.ps1
python -m web.app

```

Then open **`http://127.0.0.1:5000`** in your browser.

## 🧪 Verification Workflow

1. Confirm the top-right badge shows **`Ganache · connected`**.

2. Test off-chain state updates in `hybrid`, `ml_dsa`, and `classical` modes and verify sequence numbers, balances, hashes, and the `Signed State Ledger`.

3. Click **Run Demo** under *Nonce-Reuse Attack & Defense* to verify key recovery on reused nonces and defense under RFC 6979 and hybrid mode.

4. Hover over the *Sign vs. Verify Latency* and *On-Chain Settlement Gas* charts to inspect benchmark metrics, then test invalid/excess amounts and **Reset**.

## 📄 License

Academic research prototype developed for **Cryptography and Blockchain Applications** coursework at **KFUPM**.