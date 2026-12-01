import json
import statistics
import time
from pathlib import Path
from src.crypto.hybrid_engine import HybridCryptoEngine, ModeType

RESULTS_PATH = Path(__file__).parent / "results.json"


def _bench_op(fn, iterations: int = 100) -> dict[str, float]:
    times_ms: list[float] = []
    for _ in range(iterations):
        t0 = time.perf_counter()
        fn()
        t1 = time.perf_counter()
        times_ms.append((t1 - t0) * 1000.0)
    return {
        "mean_ms": round(statistics.mean(times_ms), 4),
        "median_ms": round(statistics.median(times_ms), 4),
        "p95_ms": round(sorted(times_ms)[int(0.95 * len(times_ms)) - 1], 4),
    }


def benchmark_variant(variant: str, mode: ModeType, iterations: int = 100) -> dict:
    msg = b"sec540|channel:0x01|seq:42|balA:750|balB:250"

    keygen_stats = _bench_op(lambda: HybridCryptoEngine(variant), iterations=max(20, iterations // 5))
    engine = HybridCryptoEngine(variant)

    sign_stats = _bench_op(lambda: engine.sign(msg, mode=mode), iterations=iterations)
    sample_bundle = engine.sign(msg, mode=mode)
    verify_stats = _bench_op(lambda: engine.verify(msg, sample_bundle), iterations=iterations)

    sizes = engine.key_sizes()
    return {
        "label": f"{variant} ({mode})" if mode != "classical" else "ECDSA secp256k1 (classical)",
        "variant": variant,
        "mode": mode,
        "signature_bytes": sample_bundle.total_sig_bytes(),
        "ecdsa_pub_bytes": sizes["ecdsa_pub_compressed"],
        "pqc_pk_bytes": sizes["ml_dsa_pk"] if mode != "classical" else 0,
        "keygen_ms": keygen_stats,
        "sign_ms": sign_stats,
        "verify_ms": verify_stats,
    }


def run_benchmarks(iterations: int = 100) -> list[dict]:
    configs = [
        ("ML-DSA-44", "classical"),
        ("ML-DSA-44", "ml_dsa"),
        ("ML-DSA-44", "hybrid"),
        ("ML-DSA-65", "ml_dsa"),
        ("ML-DSA-87", "ml_dsa"),
    ]
    rows = [benchmark_variant(var, mode, iterations=iterations) for var, mode in configs]

    print(f"{'Configuration':32s} | {'Sig (B)':8s} | {'Sign (ms)':9s} | {'Verify (ms)':11s}")
    print("-" * 70)
    for r in rows:
        print(
            f"{r['label']:32s} | "
            f"{r['signature_bytes']:8d} | "
            f"{r['sign_ms']['mean_ms']:9.4f} | "
            f"{r['verify_ms']['mean_ms']:11.4f}"
        )

    RESULTS_PATH.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"\nSaved benchmark results to {RESULTS_PATH}")
    return rows


if __name__ == "__main__":
    run_benchmarks(iterations=100)