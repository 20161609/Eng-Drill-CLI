from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence
import math

@dataclass
class PlotSummary:
    window_avg: float
    best_bucket: str
    best_score: float
    last_bucket: str
    last_score: float

def _rolling_mean(values: Sequence[float], window: int) -> List[float]:
    if window <= 1:
        return list(values)
    out: List[float] = []
    s = 0.0
    q: List[float] = []
    for v in values:
        q.append(v)
        s += v
        if len(q) > window:
            s -= q.pop(0)
        out.append(s / len(q))
    return out

def _sparkline(values: Sequence[float]) -> str:
    blocks = "▁▂▃▄▅▆▇█"
    if not values:
        return ""
    vmin = min(values)
    vmax = max(values)
    if math.isclose(vmin, vmax):
        return blocks[0] * len(values)
    out = []
    for v in values:
        idx = int((v - vmin) / (vmax - vmin) * (len(blocks) - 1))
        out.append(blocks[max(0, min(len(blocks) - 1, idx))])
    return "".join(out)

def sparkline_report(buckets: Sequence[str], avg_scores: Sequence[float]) -> str:
    if not buckets:
        return ""
    s = _sparkline(avg_scores)
    return f"{buckets[0]}  {s}  {buckets[-1]}"

def save_graph_png(
    buckets: Sequence[str],
    avg_scores: Sequence[float],
    sessions: Sequence[int],
    title: str,
    out_path: Path,
    rolling_window: int = 1,
    subtitle: str | None = None,
) -> PlotSummary:
    """
    Nicer looking chart (matplotlib + style):
      - Score line with markers
      - Rolling average (dashed)
      - Bars on secondary axis (sessions per bucket)
      - Light goal bands + last-point badge + best-point badge
    """
    try:
        import matplotlib.pyplot as plt
    except Exception as e:
        raise RuntimeError("matplotlib is required for graphing. Install: pip install matplotlib") from e

    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Style (use seaborn if available; fallback to default)
    try:
        plt.style.use("seaborn-v0_8-whitegrid")
    except Exception:
        try:
            plt.style.use("ggplot")
        except Exception:
            pass

    n = len(buckets)
    x = list(range(n))
    roll = _rolling_mean(avg_scores, rolling_window)

    fig, ax1 = plt.subplots(figsize=(12.5, 6.5))

    # goal zones (soft shading)
    ax1.axhspan(0, 60, alpha=0.06)
    ax1.axhspan(60, 75, alpha=0.06)
    ax1.axhspan(75, 90, alpha=0.06)
    ax1.axhspan(90, 100, alpha=0.06)

    # main lines
    ax1.plot(x, avg_scores, marker="o", linewidth=2.5, label="Avg score")
    if rolling_window > 1:
        ax1.plot(x, roll, linestyle="--", linewidth=2.0, label=f"Rolling ({rolling_window})")

    ax1.set_title(title, fontsize=16, fontweight="bold", pad=14)
    if subtitle:
        ax1.text(0.5, 1.01, subtitle, transform=ax1.transAxes, ha="center", va="bottom", fontsize=10, alpha=0.9)

    ax1.set_xlabel("Date", fontsize=11)
    ax1.set_ylabel("Avg Score (0–100)", fontsize=11)
    ax1.set_ylim(0, 100)

    # nicer x ticks for long series
    step = 1
    if n > 40:
        step = 4
    elif n > 24:
        step = 3
    elif n > 16:
        step = 2
    xticks = x[::step]
    ax1.set_xticks(xticks)
    ax1.set_xticklabels([buckets[i] for i in xticks], rotation=45, ha="right")

    # second axis (sessions bars)
    ax2 = ax1.twinx()
    ax2.bar(x, sessions, alpha=0.22, label="Sessions")
    ax2.set_ylabel("Sessions", fontsize=11)

    # legend (combined)
    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    if handles1 or handles2:
        ax1.legend(handles1 + handles2, labels1 + labels2, loc="upper left", frameon=True)

    # best + last annotations
    best_score = max(avg_scores) if avg_scores else 0.0
    best_idx = avg_scores.index(best_score) if avg_scores else 0
    best_bucket = buckets[best_idx] if buckets else ""

    last_idx = n - 1 if n else 0
    last_bucket = buckets[last_idx] if buckets else ""
    last_score = avg_scores[last_idx] if avg_scores else 0.0

    ax1.scatter([best_idx], [best_score], s=110, zorder=5)
    ax1.annotate(
        f"BEST\n{best_score:.1f}",
        xy=(best_idx, best_score),
        xytext=(best_idx, min(100, best_score + 14)),
        ha="center",
        arrowprops=dict(arrowstyle="->"),
        bbox=dict(boxstyle="round,pad=0.35", alpha=0.85),
    )

    ax1.scatter([last_idx], [last_score], s=110, zorder=5)
    ax1.annotate(
        f"NOW\n{last_score:.1f}",
        xy=(last_idx, last_score),
        xytext=(last_idx, min(100, last_score + 14)),
        ha="center",
        arrowprops=dict(arrowstyle="->"),
        bbox=dict(boxstyle="round,pad=0.35", alpha=0.85),
    )

    window_avg = float(sum(avg_scores) / max(1, len(avg_scores)))
    # subtle footer text
    footer = f"Window avg: {window_avg:.1f}  |  Buckets: {n}  |  Total sessions: {int(sum(sessions))}"
    fig.text(0.5, 0.01, footer, ha="center", va="bottom", fontsize=10, alpha=0.9)

    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out_path, dpi=170)
    plt.close(fig)

    return PlotSummary(
        window_avg=window_avg,
        best_bucket=best_bucket,
        best_score=float(best_score),
        last_bucket=last_bucket,
        last_score=float(last_score),
    )
