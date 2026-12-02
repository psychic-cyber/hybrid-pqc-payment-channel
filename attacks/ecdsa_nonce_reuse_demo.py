import hashlib
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature, encode_dss_signature
from src.crypto.ecdsa_engine import ECDSAEngine
from src.crypto.hybrid_engine import HybridCryptoEngine


def mask_key_hex(val: int | None) -> str:
    """Masks private key hex output while preserving prefix/suffix for verification."""
    if val is None:
        return "None"
    body = hex(val)[2:]
    if len(body) <= 10:
        return "0x[REDACTED]"
    return f"0x{body[:6]}...{body[-6:]}"


def vulnerable_sign_with_fixed_nonce(engine: ECDSAEngine, message: bytes, fixed_k: int) -> bytes:
    """Intentionally vulnerable signing helper that reuses a fixed nonce k."""
    order = engine.ORDER
    z = int.from_bytes(hashlib.sha256(message).digest(), "big") % order
    rx, _ = engine._scalar_mult(fixed_k, engine.G)
    r = rx % order
    if r == 0:
        raise ValueError("Invalid r == 0")
    s = (pow(fixed_k, -1, order) * (z + r * engine.private_int)) % order
    if s == 0:
        raise ValueError("Invalid s == 0")
    return encode_dss_signature(r, s)


def recover_private_key_from_nonce_reuse(
    msg1: bytes, sig1: bytes, msg2: bytes, sig2: bytes, order: int
) -> int | None:
    """Recovers ECDSA private key d when two different messages share nonce k."""
    r1, s1 = decode_dss_signature(sig1)
    r2, s2 = decode_dss_signature(sig2)
    if r1 != r2 or r1 == 0:
        return None

    r = r1
    z1 = int.from_bytes(hashlib.sha256(msg1).digest(), "big") % order
    z2 = int.from_bytes(hashlib.sha256(msg2).digest(), "big") % order

    # s1 - s2 = k^-1 * (z1 - z2) (mod n)  =>  k = (z1 - z2) * (s1 - s2)^-1 (mod n)
    s_diff = (s1 - s2) % order
    if s_diff == 0:
        return None
    z_diff = (z1 - z2) % order
    k = (z_diff * pow(s_diff, -1, order)) % order

    # d = (s1 * k - z1) * r^-1 (mod n)
    recovered_d = (((s1 * k - z1) % order) * pow(r, -1, order)) % order
    return recovered_d


def run_demo() -> None:
    victim = ECDSAEngine()
    actual_d = victim.private_int

    # 1. Vulnerable nonce-reuse scenario
    reused_k = 0x1A2B3C4D5E6F778899AABBCCDDEEFF00112233445566778899AABBCCDDEEFF
    msg1 = b"channel:0x01|seq:1|balA:90|balB:10"
    msg2 = b"channel:0x01|seq:2|balA:70|balB:30"

    vuln_sig1 = vulnerable_sign_with_fixed_nonce(victim, msg1, reused_k)
    vuln_sig2 = vulnerable_sign_with_fixed_nonce(victim, msg2, reused_k)
    recovered_d = recover_private_key_from_nonce_reuse(msg1, vuln_sig1, msg2, vuln_sig2, victim.ORDER)

    print("=== 1. Vulnerable Nonce-Reuse Attack ===")
    print(f"Actual private key (hex)   : {mask_key_hex(actual_d)}")
    print(f"Recovered private key (hex): {mask_key_hex(recovered_d)}")
    print(f"Private key compromised    : {recovered_d == actual_d}")

    # 2. RFC 6979 deterministic nonce defense
    rfc_sig1 = victim.sign(msg1)
    rfc_sig2 = victim.sign(msg2)
    r_rfc1, _ = decode_dss_signature(rfc_sig1)
    r_rfc2, _ = decode_dss_signature(rfc_sig2)
    rfc_recovered = recover_private_key_from_nonce_reuse(msg1, rfc_sig1, msg2, rfc_sig2, victim.ORDER)

    print("\n=== 2. RFC 6979 Defense Check ===")
    print(f"Different messages share 'r' : {r_rfc1 == r_rfc2}")
    print(f"Key recovery possible        : {rfc_recovered == actual_d}")

    # 3. Hybrid signature defense check
    hybrid = HybridCryptoEngine("ML-DSA-44")
    h_sig1 = hybrid.sign(msg1, mode="hybrid")
    h_sig2 = hybrid.sign(msg2, mode="hybrid")
    print("\n=== 3. Hybrid Mode Verification ===")
    print(f"State 1 hybrid valid         : {hybrid.verify(msg1, h_sig1)}")
    print(f"State 2 hybrid valid         : {hybrid.verify(msg2, h_sig2)}")


if __name__ == "__main__":
    run_demo()