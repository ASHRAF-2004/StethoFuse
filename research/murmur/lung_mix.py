"""Training patients only: how a candidate behaves when an equally loud lung sound is mixed in. usage: lung_mix RUN ..."""
from __future__ import annotations

import random
import sys

import numpy as np
import torch
from sklearn.metrics import roc_auc_score

from .data import CONFIG, RATE, WORK, circor_split, load_mono, lung_files, mixed, signals
from .select import load, thresholds
from .train import build, fold_of, score


def main() -> None:
    rng = random.Random(CONFIG["seed"])
    rows = circor_split()[0]
    folds, by_patient = fold_of(rows), {}
    for r in rows:
        by_patient.setdefault(r["patient"], []).append(r)
    rows = [rng.choice(v) for v in by_patient.values()]  # one recording per patient
    label, heart = np.array([r["label"] for r in rows]), signals(rows)
    lungs = [load_mono(f, RATE)[:20 * RATE] for f in rng.sample(lung_files("test"), 100)]
    inputs = {"heart only": heart, "lung 10 dB quieter": [mixed(h, rng.choice(lungs), -10) for h in heart],
              "lung equally loud": [mixed(h, rng.choice(lungs), 0) for h in heart]}
    for run in sys.argv[1:]:
        present, absent = thresholds(load(run)[0])
        nets = []
        for fold in range(CONFIG["patients"]["folds"]):
            net = build(run.split("-")[0])
            net.load_state_dict(torch.load(WORK / "runs" / run / f"fold{fold}.pt", map_location="cpu", weights_only=True))
            nets.append(net.cuda())
        print(run, "lung recording alone shown as murmur: %.2f" % np.mean(np.mean([score(n, lungs, "cuda") for n in nets], axis=0) >= present))
        for name, audio in inputs.items():
            value = np.zeros(len(rows))
            for fold, net in enumerate(nets):
                held = [i for i, r in enumerate(rows) if folds[r["patient"]] == fold]
                value[held] = score(net, [audio[i] for i in held], "cuda")
            print(f"  {name:20} AUROC {roc_auc_score(label, value):.3f} | murmur: found {np.mean(value[label == 1] >= present):.2f}"
                  f" reassured {np.mean(value[label == 1] < absent):.2f} | normal: false {np.mean(value[label == 0] >= present):.2f}", flush=True)


if __name__ == "__main__":
    main()
