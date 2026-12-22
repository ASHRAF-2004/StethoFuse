"""Patients, labels, split and cached 4 kHz audio for the murmur finding (research/configs/murmur_finding_v2.json)."""
from __future__ import annotations

import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from research.clinical.audio import load_mono

ROOT = Path(__file__).resolve().parents[2]
CONFIG = json.loads((ROOT / "research/configs/murmur_finding_v2.json").read_text(encoding="utf-8"))
RELEASE = ROOT.parents[1] / "OwnerRelease"
DATA = RELEASE / "clinical-data-20261120/extracted"
WORK = RELEASE / "murmur-v1"
RATE = CONFIG["sample_rate_hz"]


def circor_table() -> list[dict]:
    with (DATA / "circor/training_data.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def linked_patients(table: list[dict]) -> dict[str, str]:
    """Patient ID to one shared name for every ID joined by 'Additional ID'."""
    parent: dict[str, str] = {}

    def find(name: str) -> str:
        parent.setdefault(name, name)
        while parent[name] != name:
            name = parent[name]
        return name

    for row in table:
        find(row["Patient ID"])
        if row["Additional ID"] not in ("", "nan"):
            parent[find(row["Patient ID"])] = find(str(int(float(row["Additional ID"]))))
    return {row["Patient ID"]: find(row["Patient ID"]) for row in table}


def already_seen(table: list[dict]) -> set[str]:
    """Patients of the 22 December findings check (saved list)."""
    return set(json.loads((WORK / "seen_patients.json").read_text(encoding="utf-8")))


def circor_split() -> tuple[list[dict], list[dict]]:
    """(training recordings, one test recording per test patient)."""
    table, spec = circor_table(), CONFIG["patients"]
    group = linked_patients(table)
    labels = defaultdict(set)
    for row in table:
        labels[group[row["Patient ID"]]].add(row["Murmur"])
    seen = {group[p] for p in already_seen(table)}
    rng, test = random.Random(CONFIG["seed"]), set()
    for label in ("Present", "Absent"):
        pool = sorted(g for g, found in labels.items() if found == {label} and g not in seen)
        test |= set(rng.sample(pool, spec["test"][label.lower()]))
    train, held = [], []
    for row in sorted(table, key=lambda r: r["Patient ID"]):
        patient, murmur = group[row["Patient ID"]], row["Murmur"]
        files = sorted((DATA / "circor/training_data").glob(f"{row['Patient ID']}_*.wav"))
        if murmur == "Unknown" or not files:
            continue
        entry = {"patient": f"circor:{patient}", "label": int(murmur == "Present"), "source": "circor"}
        if patient in test:
            wanted = f"_{row['Most audible location']}" if murmur == "Present" else None
            named = [f for f in files if wanted and f.stem.split("_")[1] == wanted[1:]] or files
            if not any(h["patient"] == entry["patient"] for h in held):
                held.append({**entry, "file": str(rng.choice(named))})
            continue
        heard = row["Murmur locations"].split("+")
        train += [{**entry, "file": str(f)} for f in files if murmur == "Absent" or f.stem.split("_")[1] in heard]
    return train, held


def physionet() -> list[dict]:
    rows = []
    for table in sorted((DATA / "physionet2016").glob("training-*/REFERENCE.csv")):
        for name, label in csv.reader(table.open(encoding="utf-8")):
            rows.append({"patient": f"physionet:{name}", "label": int(label == "1"), "source": table.parent.name,
                         "file": str(table.parent / f"{name}.wav")})
    return rows


def bmdhs() -> list[dict]:
    rows = []
    with (DATA / "bmdhs/train.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            disease = any(row[k] == "1" for k in ("AS", "AR", "MR", "MS"))
            if disease == (row["N"] == "1"):
                continue  # no usable label
            for i in range(1, 9):
                found = sorted((DATA / "bmdhs").rglob(f"{row[f'recording_{i}']}.wav"))
                rows += [{"patient": f"bmdhs:{row['patient_id']}", "label": int(disease), "source": "bmdhs", "file": str(f)}
                         for f in found[:1]]
    return rows


def lung_files(part: str) -> list[Path]:
    """ICBHI recordings of the official 'train' or 'test' part (different patients)."""
    table = RELEASE / "analysis-20261109/evaluation-data/ICBHI_challenge_train_test.txt"
    names = [line.split() for line in table.read_text().splitlines() if line.strip()]
    folder = DATA / "icbhi/ICBHI_final_database"
    other = {name[:3] for name, kind in names if kind != part} if part == "test" else set()  # two patients are in both parts
    return [folder / f"{name}.wav" for name, kind in sorted(names)
            if kind == part and name[:3] not in other and (folder / f"{name}.wav").exists()]


def mixed(heart: np.ndarray, lung: np.ndarray, lung_db: float) -> np.ndarray:
    """Heart recording plus a lung recording at the given loudness relative to it."""
    lung = np.resize(lung, len(heart))
    return (heart / (heart.std() + 1e-9) + lung / (lung.std() + 1e-9) * 10 ** (lung_db / 20)).astype(np.float32)


def audio(row: dict, heart_track: bool = False) -> np.ndarray:
    if heart_track:
        return np.load(WORK / "heart" / f"{Path(row['file']).stem}.npy")
    return load_mono(row["file"], RATE)


def signals(rows: list[dict], heart_track: bool = False) -> list[np.ndarray]:
    """Training audio from the 4 kHz cache; `data cache` writes it once."""
    names = json.loads((WORK / "cache/index.json").read_text())["heart" if heart_track else "original"]
    store = np.load(WORK / "cache" / ("heart.npy" if heart_track else "original.npy"), mmap_mode="r")
    return [np.array(store[slice(*names[r["file"]])]) for r in rows]


def cache_signals() -> None:
    index, folder = {}, WORK / "cache"
    folder.mkdir(parents=True, exist_ok=True)
    train = circor_split()[0]
    for name, rows in (("original", train + physionet()), ("heart", train)):
        parts = [audio(r, name == "heart")[:120 * RATE] for r in rows]
        ends = np.cumsum([len(p) for p in parts]).tolist()
        index[name] = {r["file"]: [e - len(p), e] for r, p, e in zip(rows, parts, ends)}
        np.save(folder / f"{name}.npy", np.concatenate(parts))
    (folder / "index.json").write_text(json.dumps(index))


def cache_heart_tracks(shard: int, shards: int) -> None:
    """Save the app's PENN heart track of every CirCor training recording."""
    import torch
    sys.path.insert(0, str(ROOT))
    from app.m1.penn_model import PennSeparator
    separator = PennSeparator(RELEASE / "comparators/penn/app-files")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = separator.model.to(device)
    model.device = device
    time_mask, frequency_mask = separator.time_mask.to(device), separator.frequency_mask.to(device)
    separator.model = lambda x, _t, _f: [None, model(x.to(device), time_mask, frequency_mask)[1].cpu()]
    (WORK / "heart").mkdir(parents=True, exist_ok=True)
    rows = circor_split()[0]
    for row in rows[shard::shards]:
        target = WORK / "heart" / f"{Path(row['file']).stem}.npy"
        if not target.exists():
            np.save(target, separator.separate(audio(row)[:120 * RATE])[0][0])


if __name__ == "__main__":
    if sys.argv[1] == "heart":
        cache_heart_tracks(int(sys.argv[2]), int(sys.argv[3]))
    elif sys.argv[1] == "cache":
        cache_signals()
    else:
        train, held = circor_split()
        assert not {r["patient"] for r in train} & {r["patient"] for r in held}
        for name, rows in (("train", train), ("test", held), ("physionet", physionet()), ("bmdhs", bmdhs())):
            print(name, len(rows), "recordings", len({r["patient"] for r in rows}), "patients",
                  len({r["patient"] for r in rows if r["label"]}), "present or abnormal")
