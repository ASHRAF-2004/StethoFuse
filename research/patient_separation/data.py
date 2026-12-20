"""Recordings, quality checks, mixing and the pass marks. No torch here, so CI can test it."""
from __future__ import annotations

import csv
import hashlib
import json
import os
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = REPO_ROOT / "research/configs/patient_separation_v1.json"
SOURCES = ("heart", "lung")


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def config_sha256() -> str:
    # Text mode, so a checkout with Windows line endings gives the same hash.
    return hashlib.sha256(CONFIG_PATH.read_text(encoding="utf-8").encode()).hexdigest()


def band_limit(signal: np.ndarray, source: str, config: dict) -> np.ndarray:
    low, high = config["bands_hz"][source]
    rate = config["sample_rate_hz"]
    kind, edges = ("low", high) if low is None else ("band", [low, high])
    sos = butter(4, edges, kind, fs=rate, output="sos")
    return sosfiltfilt(sos, np.asarray(signal, dtype=np.float64)).astype(np.float32)


def rms(signal: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(signal, dtype=np.float64))))


def quality_problem(raw: np.ndarray, limited: np.ndarray, config: dict) -> str | None:
    rules = config["quality"]
    if raw.size < rules["min_sec"] * config["sample_rate_hz"]:
        return "too short"
    if not np.isfinite(raw).all() or raw.std() < rules["min_std"]:
        return "silent or invalid"
    if np.mean(np.abs(raw) >= 0.99 * np.abs(raw).max()) > rules["max_clipped_fraction"]:
        return "clipped"
    if rms(limited) < rules["min_in_band_rms_ratio"] * rms(raw):
        return "no sound in band"
    return None


def mix(heart, lung, level_db: float) -> tuple[np.ndarray, np.ndarray]:
    """Mix two (raw, band-limited) recordings. The raw sum is the input; the band-limited parts are the targets."""
    (h_raw, h_band), (l_raw, l_band) = heart, lung
    gain = rms(h_raw) / rms(l_raw) * 10 ** (level_db / 20)
    mixture = h_raw + gain * l_raw
    peak = np.abs(mixture).max()
    return (mixture / peak).astype(np.float32), (np.stack((h_band, gain * l_band)) / peak).astype(np.float32)


# ----- recordings -------------------------------------------------------------

def list_recordings(name: str, root: Path) -> list:
    from research.clinical import datasets
    groups = {"all": [0, 200]}
    if name == "bracets":
        return [row for place in ("Aveiro", "Thessaloniki") for row in datasets.load_bracets(root, groups, place)]
    if name == "kauh":
        return datasets.load_kauh(root, groups, filter="D")
    rows = getattr(datasets, f"load_{name}")(root, groups)
    if name == "sprsound":
        poor = {path.stem for path in (root / name).rglob("*.json")
                if '"Poor Quality"' in path.read_text(encoding="utf-8")}
        rows = [row for row in rows if row.recording_id not in poor]
    return rows


def manikin_recordings(config: dict, split: str) -> dict[str, list[tuple[str, Path]]]:
    settings = config["manikin"]
    with (REPO_ROOT / settings["manifest"]).open(encoding="utf-8", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["split"] == split]
    return {source: [(row["id"], REPO_ROOT / settings["audio"] / kind / f"{row['id']}.wav")
                     for row in rows if row["kind"] == kind]
            for source, kind in (("heart", "HS"), ("lung", "LS"))}


def _decode(config: dict, source: str, path: str):
    from research.clinical.audio import load_mono
    raw = load_mono(path, config["sample_rate_hz"])
    if raw.size < config["quality"]["min_sec"] * config["sample_rate_hz"]:
        return "too short"
    raw = raw - raw.mean()
    limited = band_limit(raw, source, config)
    problem = quality_problem(raw, limited, config)
    if problem:
        return problem
    return hashlib.sha256((raw * 32767).astype("<i2").tobytes()).hexdigest(), raw.astype(np.float32), limited


class Store:
    """Accepted recordings of one role and source: two float32 files (raw, band-limited) and an index."""

    def __init__(self, folder: Path):
        self.rows = json.loads((folder / "index.json").read_text(encoding="utf-8"))["recordings"]
        self.raw = np.memmap(folder / "raw.f32", dtype=np.float32, mode="r")
        self.band = np.memmap(folder / "band.f32", dtype=np.float32, mode="r")

    def clip(self, row: dict, start: int, size: int) -> tuple[np.ndarray, np.ndarray]:
        begin = row["offset"] + start
        return self.raw[begin:begin + size], self.band[begin:begin + size]


def build_store(folder: Path, source: str, rows: list[tuple[str, str, Path]], config: dict,
                seen: set[str], workers: int = 5) -> dict:
    """``rows`` are (dataset, subject, path). ``seen`` holds the hashes already used in another role."""
    folder.mkdir(parents=True, exist_ok=True)
    kept, rejected, offset = [], defaultdict(Counter), 0
    with ((folder / "raw.f32").open("wb") as raw_file, (folder / "band.f32").open("wb") as band_file,
          ProcessPoolExecutor(workers) as pool):
        decoded = pool.map(partial(_decode, config, source), [str(path) for _, _, path in rows], chunksize=16)
        for (dataset, subject, path), result in zip(rows, decoded):
            if isinstance(result, str) or result[0] in seen:
                rejected[dataset][result if isinstance(result, str) else "duplicate"] += 1
                continue
            digest, raw, limited = result
            seen.add(digest)
            raw_file.write(raw.tobytes())
            band_file.write(limited.tobytes())
            kept.append({"dataset": dataset, "subject": subject, "recording": path.stem, "offset": offset,
                         "samples": int(raw.size), "sha256": digest})
            offset += raw.size
    (folder / "index.json").write_text(json.dumps({"config_sha256": config_sha256(), "recordings": kept}), encoding="utf-8")
    summary = {}
    for dataset in dict.fromkeys(row[0] for row in rows):
        mine = [row for row in kept if row["dataset"] == dataset]
        summary[dataset] = {"recordings": len(mine), "subjects": len({row["subject"] for row in mine}),
                            "hours": round(sum(row["samples"] for row in mine) / config["sample_rate_hz"] / 3600, 2),
                            "rejected": dict(rejected[dataset])}
    return summary


def work_dir(config: dict) -> Path:
    return (REPO_ROOT / config["default_work_dir"]).resolve()


def prepare(config: dict, roles: list[str], manikin_roles: dict[str, str]) -> dict:
    """Decode the datasets of each role. Roles prepared first win when the same audio appears twice."""
    root = Path(os.environ.get(config["data_root_env"], REPO_ROOT / config["default_data_root"])).resolve()
    work, summary = work_dir(config), {}
    seen = {row["sha256"] for index in work.glob("*/index.json")
            if index.parent.name.rsplit("-", 1)[0] not in (*roles, *manikin_roles)
            for row in json.loads(index.read_text(encoding="utf-8"))["recordings"]}
    for role in roles:
        for source in SOURCES:
            rows = [(name, row.subject, row.path) for name in config["datasets"][role][source]
                    for row in list_recordings(name, root)]
            summary[f"{role}-{source}"] = build_store(work / f"{role}-{source}", source, rows, config, seen)
    for role, split in manikin_roles.items():
        for source, files in manikin_recordings(config, split).items():
            rows = [("hls_cmds", name, path) for name, path in files]
            summary[f"{role}-{source}"] = build_store(work / f"{role}-{source}", source, rows, config, seen)
    return summary


# ----- training examples ------------------------------------------------------

class Sampler:
    """Every step is drawn from (seed, step) alone, so a resumed run sees the same examples."""

    def __init__(self, config: dict, random_eq_db: float):
        self.settings, self.eq_db = config["training"], random_eq_db
        self.min_ratio = config["quality"]["min_in_band_rms_ratio"]
        self.size = int(self.settings["crop_sec"] * config["sample_rate_hz"])
        self.pools = {}
        for role in ("train", "manikin_train"):
            for source in SOURCES:
                store, tree = Store(work_dir(config) / f"{role}-{source}"), defaultdict(lambda: defaultdict(list))
                for row in store.rows:
                    tree[row["dataset"]][row["subject"]].append(row)
                self.pools[role, source] = store, [list(subjects.values()) for subjects in tree.values()]

    def _clip(self, role: str, source: str, rng: np.random.Generator):
        store, datasets = self.pools[role, source]
        while True:  # dataset, then patient, then recording, then position; quiet crops are drawn again
            subjects = datasets[rng.integers(len(datasets))]
            rows = subjects[rng.integers(len(subjects))]
            row = rows[rng.integers(len(rows))]
            raw, band = store.clip(row, int(rng.integers(row["samples"] - self.size + 1)), self.size)
            if rms(raw) > 1e-5 and rms(band) > self.min_ratio * rms(raw):
                break
        if self.eq_db:  # one smooth random curve on both, so the target still matches the input
            points = rng.uniform(-self.eq_db, self.eq_db, 8)
            curve = 10 ** (np.interp(np.linspace(0, 1, self.size // 2 + 1), np.linspace(0, 1, 8) ** 2, points) / 20)
            raw, band = (np.fft.irfft(np.fft.rfft(part) * curve, self.size) for part in (raw, band))
        return raw, band

    def batch(self, step: int) -> tuple[np.ndarray, np.ndarray]:
        rng = np.random.default_rng([self.settings["seed"], step])
        pairs = []
        for _ in range(self.settings["batch_size"]):
            role = "manikin_train" if rng.random() < self.settings["manikin_fraction"] else "train"
            heart, lung = self._clip(role, "heart", rng), self._clip(role, "lung", rng)
            pairs.append(mix(heart, lung, rng.uniform(*self.settings["level_db"])))
        return np.stack([mixture for mixture, _ in pairs]), np.stack([targets for _, targets in pairs])


# ----- scoring ----------------------------------------------------------------

def evaluation_pairs(config: dict, role: str, every_pair: bool = False) -> list:
    """(pair id, heart clip, lung clip). Patients are paired once at random; manikin sounds are crossed."""
    settings, chosen = config["evaluation"], {}
    stores = {source: Store(work_dir(config) / f"{role}-{source}") for source in SOURCES}
    rng = np.random.default_rng(settings["seed"])
    for source, store in stores.items():
        subjects = defaultdict(list)
        for row in store.rows:
            subjects[row["subject"]].append(row)
        rows = [options[rng.integers(len(options))] for options in subjects.values()]
        chosen[source] = [rows[i] for i in rng.permutation(len(rows))]
    pairs = ([(h, l) for h in chosen["heart"] for l in chosen["lung"]] if every_pair
             else list(zip(chosen["heart"], chosen["lung"]))[:settings["max_pairs"]])
    longest = int(settings["max_sec"] * config["sample_rate_hz"])
    out = []
    for heart, lung in pairs:
        size = min(longest, heart["samples"], lung["samples"])
        out.append((f"{heart['recording']}|{lung['recording']}",
                    stores["heart"].clip(heart, 0, size), stores["lung"].clip(lung, 0, size)))
    return out


def si_sdr(estimate: np.ndarray, reference: np.ndarray) -> float:
    estimate, reference = (np.asarray(x, dtype=np.float64) - np.mean(x, dtype=np.float64) for x in (estimate, reference))
    projection = np.dot(estimate, reference) / np.dot(reference, reference) * reference
    error = estimate - projection
    return float(10 * np.log10((np.dot(projection, projection) + 1e-8) / (np.dot(error, error) + 1e-8)))


def score(method, pairs: list, config: dict) -> np.ndarray:
    """Array (pair, level, source) of SI-SDR. ``method`` maps a mixture to (heart, lung)."""
    levels = config["evaluation"]["levels_db"]
    table = np.zeros((len(pairs), len(levels), 2))
    for i, (_, heart, lung) in enumerate(pairs):
        for j, level in enumerate(levels):
            mixture, targets = mix(heart, lung, level)
            for k, (source, estimate) in enumerate(zip(SOURCES, method(mixture))):
                table[i, j, k] = si_sdr(band_limit(estimate, source, config), targets[k])
    return table


def interval(values: np.ndarray, config: dict) -> list[float]:
    """95% bootstrap interval of the mean, resampling pairs."""
    settings = config["evaluation"]
    per_pair, rng = values.reshape(len(values), -1).mean(axis=1), np.random.default_rng(settings["seed"])
    means = per_pair[rng.integers(0, len(per_pair), (settings["bootstrap"], len(per_pair)))].mean(axis=1)
    return [round(float(x), 2) for x in np.percentile(means, [2.5, 97.5])]


def decide(scores: dict[str, np.ndarray], manikin: dict[str, np.ndarray] | None, config: dict) -> dict:
    """Apply the declared pass marks to ``new`` against ``filter`` and the named rival."""
    marks = config["pass_marks"]
    rival = marks["must_beat"]
    gain = scores["new"] - scores["filter"]
    by_source = gain.mean(axis=(0, 1))
    checks = {"mean_gain": bool(gain.mean() >= marks["mean_gain_over_filter_db"]),
              "each_source_gain": bool(by_source.min() >= marks["each_source_gain_over_filter_db"]),
              f"beats_{rival}": bool(scores["new"].mean() > scores[rival].mean())}
    result = {"gain_over_filter_db": {"mean": round(float(gain.mean()), 3), "interval_95": interval(gain, config),
                                      **{s: round(float(v), 3) for s, v in zip(SOURCES, by_source)}}}
    if manikin is not None:
        change = (manikin["new"] - manikin["current"]).mean(axis=(0, 1))
        checks["manikin_guard"] = bool(change.min() >= -marks["manikin_max_loss_per_source_db"])
        result["manikin_change_db"] = {s: round(float(v), 3) for s, v in zip(SOURCES, change)}
    return {"passed": all(checks.values()), "checks": checks, **result}
