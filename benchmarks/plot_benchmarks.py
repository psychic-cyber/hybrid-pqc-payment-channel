import json
from pathlib import Path
import matplotlib.pyplot as plt

RESULTS_PATH = Path(__file__).parent / "results.json"
OUT_PLOT_PATH = Path(__file__).parent / "benchmark_comparison.png"


def generate_plots() -> None:
    if not RESULTS_PATH.exists():
        raise FileNotFoundError(f"Missing {RESULTS_PATH}. Run `python -m benchmarks.crypto_benchmark` first.")

    data = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    labels = [row["label"] for row in data]
    sig_bytes = [row["signature_bytes"] for row in data]
    sign_mean = [row["sign_ms"]["mean_ms"] for row in data]
    verify_mean = [row["verify_ms"]["mean_ms"] for row in data]

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle("SEC 540: Classical ECDSA vs. ML-DSA vs. Hybrid Benchmarks", fontsize=13, fontweight="bold")

    # Left subplot: Signature size in bytes
    axes[0].barh(labels, sig_bytes)
    axes[0].set_xlabel("Signature Size (Bytes)")
    axes[0].set_title("Signature Size Comparison")
    axes[0].invert_yaxis()
    axes[0].grid(axis="x", linestyle="--", alpha=0.5)

    # Right subplot: Mean signing and verification latency (ms)
    x = range(len(labels))
    width = 0.38
    axes[1].bar([i - width / 2 for i in x], sign_mean, width=width, label="Sign Mean (ms)")
    axes[1].bar([i + width / 2 for i in x], verify_mean, width=width, label="Verify Mean (ms)")
    axes[1].set_ylabel("Latency (ms)")
    axes[1].set_title("Off-Chain Sign vs. Verify Latency")
    axes[1].set_xticks(list(x))
    axes[1].set_xticklabels(labels, rotation=20, ha="right", fontsize=8)
    axes[1].legend()
    axes[1].grid(axis="y", linestyle="--", alpha=0.5)

    plt.tight_layout()
    plt.savefig(OUT_PLOT_PATH, dpi=200)
    print(f"Saved plot to {OUT_PLOT_PATH}")


if __name__ == "__main__":
    generate_plots()