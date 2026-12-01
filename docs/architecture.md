# System Architecture & State Schema (SEC 540 - Team D)

## 1. Core Modes
- `classical`: ECDSA (secp256k1 / RFC 6979 deterministic nonces)
- `ml_dsa`: NIST FIPS 204 ML-DSA
- `hybrid`: Both ECDSA (RFC 6979) and ML-DSA generated and verified off-chain

## 2. Off-Chain State Format
Each payment channel state update represents a signed balance transition between Party A and Party B:
- `channel_id`: hex string
- `sequence_no`: integer (monotonically increasing)
- `balance_a`: integer / wei
- `balance_b`: integer / wei
- `mode`: `"classical" | "ml_dsa" | "hybrid"`
- `sig_ecdsa`: hex signature (optional/present in `classical` and `hybrid`)
- `sig_ml_dsa`: hex signature (optional/present in `ml_dsa` and `hybrid`)

## 3. Off-Chain vs. On-Chain Rule
- **Off-Chain:** Hybrid mode generates and verifies both ECDSA and ML-DSA signatures on every state update.
- **On-Chain (Ganache):** Settlement enforces classical ECDSA verification and channel state/policy checks while keeping ML-DSA verification off-chain to avoid excessive on-chain gas overhead.
- **Optional / Stretch Extensions:** On-chain PQC verification, HTLC, Watchtower slashing, and interactive web dashboard.