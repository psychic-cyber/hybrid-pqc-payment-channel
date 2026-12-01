import hashlib
import json
from dataclasses import dataclass, asdict
from src.crypto.hybrid_engine import HybridBundle, HybridCryptoEngine, ModeType


@dataclass
class ChannelState:
    channel_id: str
    sequence_no: int
    balance_a: int
    balance_b: int
    mode: ModeType

    def canonical_bytes(self) -> bytes:
        payload = {
            "channel_id": self.channel_id,
            "sequence_no": self.sequence_no,
            "balance_a": self.balance_a,
            "balance_b": self.balance_b,
            "mode": self.mode,
        }
        return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def state_hash(self) -> bytes:
        return hashlib.sha256(self.canonical_bytes()).digest()


@dataclass
class SignedStateUpdate:
    state: ChannelState
    sig_a: HybridBundle
    sig_b: HybridBundle


class TwoPartyPaymentChannel:
    """Off-chain two-party payment channel with monotonic sequence & balance conservation."""

    def __init__(
        self,
        channel_id: str,
        initial_a: int,
        initial_b: int,
        signer_a: HybridCryptoEngine,
        signer_b: HybridCryptoEngine,
        mode: ModeType = "hybrid",
    ):
        if initial_a < 0 or initial_b < 0 or (initial_a + initial_b) <= 0:
            raise ValueError("Invalid initial channel balances")
        self.channel_id = channel_id
        self.total_capacity = initial_a + initial_b
        self.signer_a = signer_a
        self.signer_b = signer_b
        self.mode: ModeType = mode
        self.current_state = ChannelState(
            channel_id=channel_id,
            sequence_no=0,
            balance_a=initial_a,
            balance_b=initial_b,
            mode=mode,
        )

    def create_and_sign_update(self, new_balance_a: int, new_balance_b: int) -> SignedStateUpdate:
        next_seq = self.current_state.sequence_no + 1
        candidate = ChannelState(
            channel_id=self.channel_id,
            sequence_no=next_seq,
            balance_a=new_balance_a,
            balance_b=new_balance_b,
            mode=self.mode,
        )
        msg = candidate.canonical_bytes()
        sig_a = self.signer_a.sign(msg, mode=self.mode)
        sig_b = self.signer_b.sign(msg, mode=self.mode)
        return SignedStateUpdate(state=candidate, sig_a=sig_a, sig_b=sig_b)

    def apply_update(self, update: SignedStateUpdate) -> bool:
        st = update.state
        if st.channel_id != self.channel_id:
            return False
        if st.sequence_no <= self.current_state.sequence_no:
            return False
        if st.balance_a < 0 or st.balance_b < 0:
            return False
        if (st.balance_a + st.balance_b) != self.total_capacity:
            return False
        if st.mode != self.mode:
            return False

        msg = st.canonical_bytes()
        if not self.signer_a.verify(msg, update.sig_a):
            return False
        if not self.signer_b.verify(msg, update.sig_b):
            return False

        self.current_state = st
        return True

    def to_dict(self) -> dict:
        return {
            "channel_id": self.channel_id,
            "total_capacity": self.total_capacity,
            "state": asdict(self.current_state),
        }


if __name__ == "__main__":
    alice = HybridCryptoEngine("ML-DSA-44")
    bob = HybridCryptoEngine("ML-DSA-44")

    ch = TwoPartyPaymentChannel(
        channel_id="0xsec540ch01",
        initial_a=100,
        initial_b=50,
        signer_a=alice,
        signer_b=bob,
        mode="hybrid",
    )

    u1 = ch.create_and_sign_update(new_balance_a=80, new_balance_b=70)
    applied = ch.apply_update(u1)

    # Replay / stale sequence check
    stale_ok = ch.apply_update(u1)

    print("Update 1 applied:", applied)
    print("Current state:", ch.current_state)
    print("Replay/stale accepted:", stale_ok)