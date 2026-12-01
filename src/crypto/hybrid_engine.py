from dataclasses import dataclass
from typing import Literal
from dilithium_py.ml_dsa import ML_DSA_44, ML_DSA_65, ML_DSA_87
from src.crypto.ecdsa_engine import ECDSAEngine

ModeType = Literal["classical", "ml_dsa", "hybrid"]

ML_DSA_VARIANTS = {
    "ML-DSA-44": ML_DSA_44,
    "ML-DSA-65": ML_DSA_65,
    "ML-DSA-87": ML_DSA_87,
}


@dataclass
class HybridBundle:
    mode: ModeType
    ecdsa_sig: bytes | None = None
    ml_dsa_sig: bytes | None = None

    def total_sig_bytes(self) -> int:
        ecdsa_len = len(self.ecdsa_sig) if self.ecdsa_sig else 0
        pqc_len = len(self.ml_dsa_sig) if self.ml_dsa_sig else 0
        return ecdsa_len + pqc_len


class HybridCryptoEngine:
    """Supports Classical (ECDSA + RFC 6979), ML-DSA (FIPS 204 / CRYSTALS-Dilithium), and Hybrid modes."""

    def __init__(self, ml_dsa_variant: str = "ML-DSA-44"):
        if ml_dsa_variant not in ML_DSA_VARIANTS:
            raise ValueError(f"Unsupported ML-DSA variant: {ml_dsa_variant}")
        self.ml_dsa_variant = ml_dsa_variant
        self.ml_dsa = ML_DSA_VARIANTS[ml_dsa_variant]

        self.ecdsa = ECDSAEngine()
        self.pqc_pk, self.pqc_sk = self.ml_dsa.keygen()

    def key_sizes(self) -> dict[str, int]:
        return {
            "ecdsa_pub_compressed": len(self.ecdsa.public_key_bytes(compressed=True)),
            "ml_dsa_pk": len(self.pqc_pk),
            "ml_dsa_sk": len(self.pqc_sk),
        }

    def sign(self, message: bytes, mode: ModeType = "hybrid") -> HybridBundle:
        if mode == "classical":
            return HybridBundle(mode=mode, ecdsa_sig=self.ecdsa.sign(message))
        if mode == "ml_dsa":
            return HybridBundle(mode=mode, ml_dsa_sig=self.ml_dsa.sign(self.pqc_sk, message))
        if mode == "hybrid":
            return HybridBundle(
                mode=mode,
                ecdsa_sig=self.ecdsa.sign(message),
                ml_dsa_sig=self.ml_dsa.sign(self.pqc_sk, message),
            )
        raise ValueError(f"Unsupported signing mode: {mode}")

    def verify(self, message: bytes, bundle: HybridBundle) -> bool:
        """Off-chain verification rule: both ECDSA and ML-DSA must verify in hybrid mode."""
        if bundle.mode == "classical":
            if bundle.ecdsa_sig is None:
                return False
            return ECDSAEngine.verify(self.ecdsa.public_key, message, bundle.ecdsa_sig)

        if bundle.mode == "ml_dsa":
            if bundle.ml_dsa_sig is None:
                return False
            return self.ml_dsa.verify(self.pqc_pk, message, bundle.ml_dsa_sig)

        if bundle.mode == "hybrid":
            if bundle.ecdsa_sig is None or bundle.ml_dsa_sig is None:
                return False
            ecdsa_ok = ECDSAEngine.verify(self.ecdsa.public_key, message, bundle.ecdsa_sig)
            pqc_ok = self.ml_dsa.verify(self.pqc_pk, message, bundle.ml_dsa_sig)
            return ecdsa_ok and pqc_ok

        return False


if __name__ == "__main__":
    engine = HybridCryptoEngine("ML-DSA-44")
    msg = b"channel:0x01|seq:1|balA:90|balB:10"

    for m in ("classical", "ml_dsa", "hybrid"):
        b = engine.sign(msg, mode=m)
        ok = engine.verify(msg, b)
        tampered_ok = engine.verify(b"tampered-" + msg, b)
        print(f"Mode={m:9s} | Valid={str(ok):5s} | TamperedValid={str(tampered_ok):5s} | SigBytes={b.total_sig_bytes()}")

    print("Key sizes (bytes):", engine.key_sizes())