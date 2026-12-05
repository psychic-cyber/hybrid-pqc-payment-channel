import hashlib
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature, encode_dss_signature
from cryptography.exceptions import InvalidSignature


def _rfc6979_k(priv_int: int, order: int, msg_hash: bytes) -> int:
    """RFC 6979 deterministic nonce generation using HMAC-SHA256."""
    import hmac

    qlen = order.bit_length()
    holen = hashlib.sha256().digest_size
    rolen = (qlen + 7) // 8

    def int2octets(val: int) -> bytes:
        return val.to_bytes(rolen, "big")

    def bits2octets(bits: bytes) -> bytes:
        b_int = int.from_bytes(bits, "big") % order
        return int2octets(b_int)

    x_octets = int2octets(priv_int)
    h1_octets = bits2octets(msg_hash)

    v = b"\x01" * holen
    k = b"\x00" * holen

    k = hmac.new(k, v + b"\x00" + x_octets + h1_octets, hashlib.sha256).digest()
    v = hmac.new(k, v, hashlib.sha256).digest()
    k = hmac.new(k, v + b"\x01" + x_octets + h1_octets, hashlib.sha256).digest()
    v = hmac.new(k, v, hashlib.sha256).digest()

    while True:
        t = bytearray()
        while len(t) < rolen:
            v = hmac.new(k, v, hashlib.sha256).digest()
            t.extend(v)
        cand = int.from_bytes(bytes(t), "big")
        if 1 <= cand < order:
            return cand
        k = hmac.new(k, v + b"\x00", hashlib.sha256).digest()
        v = hmac.new(k, v, hashlib.sha256).digest()


class ECDSAEngine:
    """Classical ECDSA on secp256k1 with RFC 6979 deterministic nonces."""

    CURVE = ec.SECP256K1()
    ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
    G = (
        0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
        0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8,
    )

    def __init__(self, private_key: ec.EllipticCurvePrivateKey | None = None):
        if private_key is None:
            self.private_key = ec.generate_private_key(self.CURVE)
        else:
            self.private_key = private_key
        self.public_key = self.private_key.public_key()

    @property
    def private_int(self) -> int:
        return self.private_key.private_numbers().private_value

    def public_key_bytes(self, compressed: bool = True) -> bytes:
        enc = (
            serialization.Encoding.X962
        )
        fmt = (
            serialization.PublicFormat.CompressedPoint
            if compressed
            else serialization.PublicFormat.UncompressedPoint
        )
        return self.public_key.public_bytes(enc, fmt)

    def sign(self, message: bytes) -> bytes:
        """Sign message deterministically using RFC 6979."""

        digest = hashlib.sha256(message).digest()
        z = int.from_bytes(digest, "big") % self.ORDER

        k = _rfc6979_k(
            self.private_int,
            self.ORDER,
            digest,
        )

        rx, _ = self._scalar_mult(k, self.G)
        r = rx % self.ORDER
        if r == 0:
            raise ValueError("Invalid r == 0 in ECDSA signing")

        k_inv = pow(k, -1, self.ORDER)
        s = (k_inv * (z + r * self.private_int)) % self.ORDER
        if s == 0:
            raise ValueError("Invalid s == 0 in ECDSA signing")

        # Normalize low-S for canonical signature
        if s > self.ORDER // 2:
            s = self.ORDER - s

        return encode_dss_signature(r, s)

    @staticmethod
    def verify(public_key: ec.EllipticCurvePublicKey, message: bytes, signature: bytes) -> bool:
        try:
            public_key.verify(signature, message, ec.ECDSA(hashes.SHA256()))
            return True
        except InvalidSignature:
            return False

    @classmethod
    def _point_add(cls, p1, p2):
        if p1 is None:
            return p2
        if p2 is None:
            return p1
        x1, y1 = p1
        x2, y2 = p2
        if x1 == x2 and y1 != y2:
            return None
        if x1 == x2:
            m = (3 * x1 * x1 * pow(2 * y1, -1, cls.CURVE.key_size and 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141 or 1))
            # Use secp256k1 field prime p
            p = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
            m = (3 * x1 * x1 * pow(2 * y1, -1, p)) % p
        else:
            p = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
            m = ((y2 - y1) * pow(x2 - x1, -1, p)) % p
        x3 = (m * m - x1 - x2) % p
        y3 = (m * (x1 - x3) - y1) % p
        return (x3, y3)

    @classmethod
    def _scalar_mult(cls, k: int, point):
        result = None
        addend = point
        while k > 0:
            if k & 1:
                result = cls._point_add(result, addend)
            addend = cls._point_add(addend, addend)
            k >>= 1
        return result


if __name__ == "__main__":
    engine = ECDSAEngine()
    msg = b"sec540-channel-state-1"
    sig1 = engine.sign(msg)
    sig2 = engine.sign(msg)
    valid = ECDSAEngine.verify(engine.public_key, msg, sig1)
    print(f"Deterministic match: {sig1 == sig2}")
    print(f"Signature length (DER bytes): {len(sig1)}")
    print(f"Signature valid: {valid}")