
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

OUTPUT_DIR = Path(__file__).resolve().parent / "docs" / "assets"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white"
})

# GRAPH 1: Independent V3 vs Guarded Recovery

metrics = [
    "Decision Accuracy",
    "Clean Preservation",
    "Correction Accuracy",
    "Explicit Abstention Recall",
    "Safe Withholding",
    "Audited Natural Coverage",
    "Audited Corruption Restoration"
]

v3 = [85, 95, 90, 70, 100, 59.05, 45.45]
guarded = [90, 100, 90, 80, 100, 85.71, 81.82]

y = np.arange(len(metrics))
height = 0.32

fig, ax = plt.subplots(figsize=(12, 6.5))

bars1 = ax.barh(
    y - height / 2,
    v3,
    height,
    label="Independent V3",
    color="#94A3B8"
)

bars2 = ax.barh(
    y + height / 2,
    guarded,
    height,
    label="Guarded Recovery (Post-hoc)",
    color="#0D9488"
)

ax.bar_label(bars1, fmt="%.2f%%", padding=4, fontsize=9)
ax.bar_label(bars2, fmt="%.2f%%", padding=4, fontsize=9)

ax.set_yticks(y)
ax.set_yticklabels(metrics)
ax.invert_yaxis()
ax.set_xlim(0, 115)
ax.set_xlabel("Performance (%)")
ax.set_title(
    "Numeritas — Research Performance",
    fontsize=17,
    fontweight="bold",
    loc="left",
    pad=20
)

ax.grid(axis="x", alpha=0.15)
ax.set_axisbelow(True)
ax.legend(loc="lower right")

fig.text(
    0.02, 0.015,
    "Guarded Recovery results are post-hoc replay results, "
    "not independent generalization performance.",
    fontsize=9,
    color="#64748B"
)

fig.tight_layout(rect=[0, 0.05, 1, 1])

fig.savefig(
    OUTPUT_DIR / "research_results.svg",
    bbox_inches="tight"
)

plt.close(fig)

# GRAPH 2: Independent baseline comparison

methods = [
    "GPT Direct",
    "GPT Verification-only",
    "Numeritas V2",
    "Numeritas V3"
]

accuracy = [26.67, 53.33, 78.33, 85.00]

colors = [
    "#CBD5E1",
    "#94A3B8",
    "#64748B",
    "#0D9488"
]

fig, ax = plt.subplots(figsize=(10, 5))

bars = ax.barh(methods, accuracy, color=colors)

ax.bar_label(
    bars,
    fmt="%.2f%%",
    padding=5,
    fontsize=11
)

ax.invert_yaxis()
ax.set_xlim(0, 105)
ax.set_xlabel("Decision Accuracy (%)")
ax.set_title(
    "Numeritas — Independent Baseline Comparison",
    fontsize=16,
    fontweight="bold",
    loc="left",
    pad=20
)

ax.grid(axis="x", alpha=0.15)
ax.set_axisbelow(True)

fig.text(
    0.02, 0.015,
    "Evaluation on 60 matched controlled cases "
    "from 20 previously unseen scientific papers.",
    fontsize=9,
    color="#64748B"
)

fig.tight_layout(rect=[0, 0.05, 1, 1])

fig.savefig(
    OUTPUT_DIR / "baseline_comparison.svg",
    bbox_inches="tight"
)

plt.close(fig)

print("Visualization generation completed.")
print("Output directory:", OUTPUT_DIR)

for path in sorted(OUTPUT_DIR.glob("*.svg")):
    print("Generated:", path.name)
