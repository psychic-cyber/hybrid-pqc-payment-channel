import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import contextlib
import io
import json
from flask import Flask, jsonify, render_template, request, send_file
from web3 import Web3

from attacks.ecdsa_nonce_reuse_demo import run_demo
from contracts.deploy_and_settle import GANACHE_URL
from src.crypto.hybrid_engine import HybridCryptoEngine, ModeType
from src.crypto.payment_channel import TwoPartyPaymentChannel

BASE_DIR = ROOT_DIR
BENCHMARKS_DIR = BASE_DIR / "benchmarks"
RESULTS_JSON = BENCHMARKS_DIR / "results.json"
GAS_RESULTS_JSON = BENCHMARKS_DIR / "gas_results.json"
CHART_PNG = BENCHMARKS_DIR / "benchmark_comparison.png"

app = Flask(__name__, template_folder="templates")

INITIAL_A = 100
INITIAL_B = 100
signer_a = HybridCryptoEngine("ML-DSA-44")
signer_b = HybridCryptoEngine("ML-DSA-44")

last_tx_meta: dict | None = None
state_history: list[dict] = []


def _make_channel() -> TwoPartyPaymentChannel:
    return TwoPartyPaymentChannel(
        channel_id="sec540-channel-001",
        initial_a=INITIAL_A,
        initial_b=INITIAL_B,
        signer_a=signer_a,
        signer_b=signer_b,
        mode="hybrid",
    )


channel = _make_channel()


def _load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _ganache_connected() -> bool:
    try:
        w3 = Web3(Web3.HTTPProvider(GANACHE_URL, request_kwargs={"timeout": 1.2}))
        return bool(w3.is_connected())
    except Exception:
        return False


def _extract_state_hash(ch: TwoPartyPaymentChannel) -> str:
    for attr in ("latest_update", "current_state", "state", "last_update"):
        obj = getattr(ch, attr, None)
        if obj is not None:
            st = getattr(obj, "state", obj)
            if hasattr(st, "state_hash") and callable(st.state_hash):
                h = st.state_hash()
                return h.hex() if isinstance(h, (bytes, bytearray)) else str(h)
    return ""


def _serialize_channel(ch: TwoPartyPaymentChannel) -> dict:
    data = dict(ch.to_dict() or {})

    def _find_num(keys: tuple[str, ...], attrs: tuple[str, ...]):
        for k in keys:
            if k in data and data[k] is not None:
                return data[k]
        for a in attrs:
            val = getattr(ch, a, None)
            if val is not None:
                return val
        st = getattr(ch, "current_state", None) or getattr(ch, "state", None)
        if st is not None:
            for a in attrs:
                val = getattr(st, a, None)
                if val is not None:
                    return val
        return None

    bal_a = _find_num(("balance_a", "bal_a", "party_a_balance", "a"), ("balance_a", "bal_a", "initial_a"))
    bal_b = _find_num(("balance_b", "bal_b", "party_b_balance", "b"), ("balance_b", "bal_b", "initial_b"))
    seq = _find_num(("sequence_no", "nonce", "seq", "sequence"), ("sequence_no", "nonce", "seq"))
    ch_id = data.get("channel_id") or getattr(ch, "channel_id", "")
    mode = data.get("mode") or getattr(ch, "mode", "")
    state_hash = data.get("state_hash") or _extract_state_hash(ch)

    if last_tx_meta and bal_a is None and bal_b is None:
        bal_a = last_tx_meta.get("balance_a", bal_a)
        bal_b = last_tx_meta.get("balance_b", bal_b)

    data.update(
        {
            "channel_id": ch_id,
            "balance_a": bal_a if bal_a is not None else "—",
            "balance_b": bal_b if bal_b is not None else "—",
            "sequence_no": seq if seq is not None else "—",
            "mode": mode,
            "state_hash": state_hash,
        }
    )
    return data


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/state")
def api_state():
    return jsonify(
        {
            "channel": _serialize_channel(channel),
            "last_update": last_tx_meta,
            "history": state_history,
            "ganache_connected": _ganache_connected(),
            "ganache_url": GANACHE_URL,
            "crypto_benchmarks": _load_json(RESULTS_JSON, []),
            "gas_benchmarks": _load_json(GAS_RESULTS_JSON, {}),
            "chart_available": CHART_PNG.exists(),
        }
    )


@app.route("/api/channel/update", methods=["POST"])
def api_channel_update():
    global last_tx_meta, state_history
    payload = request.get_json(force=True) or {}
    sender = str(payload.get("sender", "A")).upper()
    amount = int(payload.get("amount", 10))
    mode: ModeType = payload.get("mode", "hybrid")

    if sender not in ("A", "B"):
        return jsonify({"ok": False, "error": "Sender must be A or B"}), 400
    if mode not in ("classical", "ml_dsa", "hybrid"):
        return jsonify({"ok": False, "error": f"Invalid mode: {mode}"}), 400
    if amount <= 0:
        return jsonify({"ok": False, "error": "Amount must be greater than 0"}), 400

    ch_view = _serialize_channel(channel)
    raw_a = ch_view["balance_a"]
    raw_b = ch_view["balance_b"]
    if isinstance(raw_a, str) or isinstance(raw_b, str):
        return jsonify({"ok": False, "error": "Channel balances unavailable"}), 400

    bal_a = int(raw_a)
    bal_b = int(raw_b)

    if sender == "A":
        if amount > bal_a:
            return jsonify({"ok": False, "error": f"Party A balance ({bal_a}) is not enough for {amount}"}), 400
        new_a, new_b = bal_a - amount, bal_b + amount
    else:
        if amount > bal_b:
            return jsonify({"ok": False, "error": f"Party B balance ({bal_b}) is not enough for {amount}"}), 400
        new_a, new_b = bal_a + amount, bal_b - amount

    try:
        if hasattr(channel, "mode"):
            channel.mode = mode
        signed_update = channel.create_and_sign_update(new_a, new_b)

        if not channel.apply_update(signed_update):
            return jsonify({
                "ok": False,
                "error": "Channel state update rejected: validation failed."
            }), 400

        st = signed_update.state
        h = st.state_hash() if hasattr(st, "state_hash") and callable(st.state_hash) else ""
        state_hash_hex = h.hex() if isinstance(h, (bytes, bytearray)) else str(h)

        update_info = {
            "sender": sender,
            "amount": amount,
            "sequence_no": st.sequence_no,
            "balance_a": st.balance_a,
            "balance_b": st.balance_b,
            "mode": getattr(st, "mode", mode),
            "state_hash": state_hash_hex,
            "sig_a_bytes": signed_update.sig_a.total_sig_bytes(),
            "sig_b_bytes": signed_update.sig_b.total_sig_bytes(),
        }
        last_tx_meta = update_info
        state_history = [update_info, *state_history][:12]

        return jsonify(
            {
                "ok": True,
                "update": update_info,
                "history": state_history,
                "channel": _serialize_channel(channel),
            }
        )
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.route("/api/channel/reset", methods=["POST"])
def api_channel_reset():
    global channel, last_tx_meta, state_history
    channel = _make_channel()
    last_tx_meta = None
    state_history = []
    return jsonify({"ok": True, "history": state_history, "channel": _serialize_channel(channel)})


@app.route("/api/attack/nonce-reuse", methods=["POST"])
def api_nonce_reuse():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ret = run_demo()
    logs = buf.getvalue().strip()
    return jsonify({"ok": True, "logs": logs, "return_value": ret})


@app.route("/api/chart")
def api_chart():
    if not CHART_PNG.exists():
        return jsonify({"error": "Benchmark chart not found"}), 404
    return send_file(CHART_PNG, mimetype="image/png")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)