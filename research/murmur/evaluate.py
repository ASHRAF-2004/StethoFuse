"""The one-time test of protocol v2 with the app's own decoder and analysis engine on the CPU. usage: evaluate MODELS_FOLDER
Writes research/evidence/murmur_finding_v2.json and refuses to run again when it exists."""
from __future__ import annotations

import hashlib
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

from .data import CONFIG, DATA, RATE, ROOT, bmdhs, circor_split, load_mono, mixed

EVIDENCE = ROOT / "research/evidence/murmur_finding_v2.json"
ENGINE = None


def start(folder: str) -> None:
    global ENGINE
    from app.m1.analysis_engine import AnalysisEngine
    ENGINE = object.__new__(AnalysisEngine)
    ENGINE.root = Path(folder).resolve(strict=True)
    ENGINE.manifest = json.loads((ENGINE.root / "manifest.json").read_text())
    ENGINE.loaded = {"heart": ENGINE._load("heart")}


def finding(job: tuple[dict, str | None]) -> dict:
    row, lung = job
    from app.m1.penn_model import PennSeparator
    canonical = PennSeparator.decode(Path(row["file"]).read_bytes())[0][:120 * RATE]
    if lung:
        canonical = mixed(canonical, load_mono(lung, RATE), 0)
    shown, windows = ENGINE.murmur(canonical, RATE)
    logits = [np.log(max(w["scores"][1], 1e-7) / max(w["scores"][0], 1e-7)) for w in windows]
    return {"patient": row["patient"], "file": Path(row["file"]).name, "label": row["label"], "finding": shown,
            "score": float(np.mean(logits)) if logits else None}


def wilson(k: int, n: int) -> list[float]:
    p, z = k / n, 1.96
    middle, half = p + z * z / (2 * n), z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((middle - half) / (1 + z * z / n), 3), round((middle + half) / (1 + z * z / n), 3)]


def auroc(label, score, repeats: int = 2000) -> dict:
    label, score, rng = np.array(label), np.array(score), np.random.default_rng(CONFIG["seed"])
    a, b = np.flatnonzero(label == 1), np.flatnonzero(label == 0)
    values = []
    for _ in range(repeats):
        i = np.concatenate([rng.choice(a, len(a)), rng.choice(b, len(b))])
        values.append(roc_auc_score(label[i], score[i]))
    return {"value": round(roc_auc_score(label, score), 3), "ci95": [round(float(v), 3) for v in np.quantile(values, [0.025, 0.975])]}


def rates(rows: list[dict]) -> dict:
    out = {}
    for name, label in (("murmur", 1), ("no_murmur", 0)):
        group = [r["finding"] for r in rows if r["label"] == label]
        out[name] = {"count": len(group), **{f: {"count": group.count(f), "rate": round(group.count(f) / len(group), 3),
                                               "ci95": wilson(group.count(f), len(group))} for f in ("present", "uncertain", "absent")}}
    return out


def main() -> None:
    if EVIDENCE.exists():
        raise SystemExit("The test was already used.")
    folder = sys.argv[1]
    test = circor_split()[1]
    lungs, rng = sorted((DATA / "kauh").rglob("*.wav")), random.Random(CONFIG["seed"])
    jobs = {"test_patients": [(r, None) for r in test], "test_patients_with_lung_sounds": [(r, str(rng.choice(lungs))) for r in test],
            "other_hospital": [(r, None) for r in bmdhs()]}
    with ProcessPoolExecutor(5, initializer=start, initargs=(folder,)) as pool:
        rows = {name: list(pool.map(finding, part, chunksize=8)) for name, part in jobs.items()}
    result = {"protocol": CONFIG["protocol"], "manifest_sha256": hashlib.sha256((Path(folder) / "manifest.json").read_bytes()).hexdigest()}
    for name, part in rows.items():
        scored = [r for r in part if r["score"] is not None]
        if name == "other_hospital":
            patients = sorted({r["patient"] for r in scored})
            mean = {p: np.mean([r["score"] for r in scored if r["patient"] == p]) for p in patients}
            kind = {r["patient"]: r["label"] for r in scored}
            area = auroc([kind[p] for p in patients], [mean[p] for p in patients])
        else:
            area = auroc([r["label"] for r in scored], [r["score"] for r in scored])
        result[name] = {"auroc": area, "shown": rates(part), "without_score": len(part) - len(scored)}
    a, b, c = (result[k] for k in ("test_patients", "other_hospital", "test_patients_with_lung_sounds"))
    bar, other, lung = CONFIG["pass_bar_test_patients"], CONFIG["pass_bar_other_hospital"], CONFIG["pass_bar_with_lung_sounds"]
    result["checks"] = {
        "test: AUROC lower bound": a["auroc"]["ci95"][0] >= bar["min_auroc_ci_low"],
        "test: murmurs found": a["shown"]["murmur"]["present"]["rate"] >= bar["min_murmur_patients_shown_present"],
        "test: false murmurs": a["shown"]["no_murmur"]["present"]["rate"] <= bar["max_no_murmur_patients_shown_present"],
        "test: murmur patients shown no clear murmur": a["shown"]["murmur"]["absent"]["rate"] <= bar["max_murmur_patients_shown_absent"],
        "other hospital: AUROC lower bound": b["auroc"]["ci95"][0] >= other["min_auroc_ci_low"],
        "other hospital: false murmurs": b["shown"]["no_murmur"]["present"]["rate"] <= other["max_normal_recordings_shown_present"],
        "lung sounds: false murmurs": c["shown"]["no_murmur"]["present"]["rate"] <= lung["max_no_murmur_patients_shown_present"],
        "lung sounds: murmur patients shown no clear murmur": c["shown"]["murmur"]["absent"]["rate"] <= lung["max_murmur_patients_shown_absent"]}
    result["recordings"] = rows
    EVIDENCE.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k != "recordings"}, indent=1))


if __name__ == "__main__":
    main()
