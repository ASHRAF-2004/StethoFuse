"""Compare finished candidates on training patients and fix the decision thresholds. Never reads the test patients.
usage: select            table of candidates
       select RUN[+RUN]  thresholds for a candidate (two runs: mean of their scores)"""
from __future__ import annotations

import json
import sys
from collections import defaultdict

import numpy as np
from sklearn.metrics import roc_auc_score

from .data import CONFIG, WORK

FALSE_MURMUR, MISSED = 0.08, 0.06  # decision_rule in the protocol


def load(run: str) -> tuple[dict, dict]:
    """Out-of-fold {file: (patient, label, logit)} and per-hospital PhysioNet scores."""
    out, outside = {}, defaultdict(list)
    for fold in range(CONFIG["patients"]["folds"]):
        data = json.loads((WORK / "runs" / run / f"fold{fold}.json").read_text())
        out.update({name: (patient, label, value) for patient, name, label, value in data["rows"]})
        for source, label, value in data.get("physionet", []):
            outside[source].append((label, value))
    return out, outside


def combine(runs: list[str]) -> dict:
    parts = [load(r)[0] for r in runs]
    return {k: (v[0], v[1], float(np.mean([p[k][2] for p in parts]))) for k, v in parts[0].items()}


def thresholds(rows: dict) -> tuple[float, float]:
    label = np.array([r[1] for r in rows.values()])
    value = np.array([r[2] for r in rows.values()])
    present = next(t for t in np.sort(value) if np.mean(value[label == 0] >= t) <= FALSE_MURMUR)
    absent = [t for t in np.sort(value) if np.mean(value[label == 1] < t) <= MISSED][-1]
    return float(max(present, absent)), float(min(present, absent))


def summary(rows: dict) -> dict:
    label = np.array([r[1] for r in rows.values()])
    value = np.array([r[2] for r in rows.values()])
    present, absent = thresholds(rows)
    return {"auroc": roc_auc_score(label, value), "present": present, "absent": absent,
            "murmur shown present": float(np.mean(value[label == 1] >= present)),
            "murmur shown absent": float(np.mean(value[label == 1] < absent)),
            "normal shown present": float(np.mean(value[label == 0] >= present)),
            "normal shown absent": float(np.mean(value[label == 0] < absent))}


def main() -> None:
    if len(sys.argv) > 1:
        runs = sys.argv[1].split("+")
        print(json.dumps({"runs": runs, **summary(combine(runs))}, indent=1))
        return
    folder = WORK / "runs"
    done = sorted(p.name for p in folder.iterdir() if len(list(p.glob("fold*.json"))) == CONFIG["patients"]["folds"])
    for run in done:
        rows, outside = load(run)
        s = summary(rows)
        hospitals = " ".join(f"{k[-1]}:{roc_auc_score(*zip(*v)):.2f}" for k, v in sorted(outside.items()))
        pooled = [x for v in outside.values() for x in v]
        print(f"{run:32} AUROC {s['auroc']:.3f} | murmur: found {s['murmur shown present']:.2f} reassured {s['murmur shown absent']:.2f}"
              f" | normal: false {s['normal shown present']:.2f} clear {s['normal shown absent']:.2f}"
              + (f" | PhysioNet {roc_auc_score(*zip(*pooled)):.3f} ({hospitals})" if pooled else ""))


if __name__ == "__main__":
    main()
