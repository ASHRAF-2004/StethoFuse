"""Patient-wise cross-validation of one candidate on training patients. usage: train NAME-INPUT-EXTRA ...
NAME small_cnn|cnn14, INPUT original|heart, EXTRA none|physionet|physionetlung. The number of epochs is fixed before the run."""
from __future__ import annotations

import json
import random
import sys
import time

import numpy as np
import torch
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

from .data import CONFIG, RATE, RELEASE, WORK, circor_split, load_mono, lung_files, mixed, physionet, signals
from .model import WINDOW, FineTunedCnn14, SmallCnn, windows

SETTINGS = {"small_cnn": {"epochs": 30, "batch": 64, "rate": 1e-3, "decay": 1e-2},
            "cnn14": {"epochs": 12, "batch": 32, "rate": 1e-4, "decay": 1e-2}}
WINDOWS_PER_EPOCH = 3200


def fold_of(rows: list[dict]) -> dict[str, int]:
    """Same patient folds for every candidate."""
    label = {}
    for r in rows:
        label[r["patient"]] = max(label.get(r["patient"], 0), r["label"])
    names = sorted(label)
    split = StratifiedKFold(CONFIG["patients"]["folds"], shuffle=True, random_state=CONFIG["seed"])
    return {names[i]: k for k, (_, part) in enumerate(split.split(names, [label[n] for n in names])) for i in part}


class NativeBatchNorm(torch.nn.BatchNorm2d):
    """Same calculation without MIOpen, whose batch-norm kernel does not compile on Windows."""
    def forward(self, x):
        with torch.backends.cudnn.flags(enabled=False):
            return super().forward(x)


def build(name: str):
    model = SmallCnn() if name == "small_cnn" else FineTunedCnn14(
        RELEASE / "clinical-data-20261120/panns/Cnn14_16k_mAP=0.438.pth")
    for module in model.modules():
        if type(module) is torch.nn.BatchNorm2d:
            module.__class__ = NativeBatchNorm
    return model


class Sampler:
    """Half murmur, half not; every patient has the same chance, then a random recording and window."""
    def __init__(self, rows, signals, seed):
        self.by_label, self.signals, self.rng = ({}, {}), signals, random.Random(seed)
        for i, r in enumerate(rows):
            self.by_label[r["label"]].setdefault(r["patient"], []).append(i)
        self.names = [sorted(d) for d in self.by_label]

    def draw(self, count):
        out, labels = np.empty((count, WINDOW), np.float32), np.empty(count, np.float32)
        for n in range(count):
            y = n % 2
            x = self.signals[self.rng.choice(self.by_label[y][self.rng.choice(self.names[y])])]
            if len(x) < WINDOW:
                x = np.tile(x, WINDOW // len(x) + 1)
            start = self.rng.randrange(len(x) - WINDOW + 1)
            out[n], labels[n] = x[start:start + WINDOW], y
        return out, labels


def augment(x: torch.Tensor) -> torch.Tensor:
    """Different microphone response, background noise and polarity; never the timing."""
    n, size = x.shape
    x = x / (x.std(dim=1, keepdim=True) + 1e-8)
    spectrum = torch.fft.rfft(x)
    knots = torch.randn(n, 1, 8, device=x.device) * 4  # dB, smooth over 0-2000 Hz
    gain = 10 ** (torch.nn.functional.interpolate(knots, size=spectrum.shape[1], mode="linear", align_corners=True)[:, 0] / 20)
    tilt = torch.linspace(0, 1, spectrum.shape[1], device=x.device).clamp_min(0.01) ** (-torch.rand(n, 1, device=x.device))
    noise = torch.fft.irfft(torch.fft.rfft(torch.randn_like(x)) * tilt, n=size)
    noise = noise / noise.std(dim=1, keepdim=True)
    level = 10 ** (-(5 + 30 * torch.rand(n, 1, device=x.device)) / 20)
    sign = torch.randint(0, 2, (n, 1), device=x.device) * 2 - 1
    return sign * (torch.fft.irfft(spectrum * gain, n=size) + level * noise)


@torch.inference_mode()
def score(model, recordings, device, size=64) -> list[float]:
    """Mean window logit per recording. One fixed batch size: the AMD driver compiles new code for every new size."""
    model.eval()
    parts = [windows(x)[1] for x in recordings]
    owner = np.repeat(np.arange(len(parts)), [len(p) for p in parts])
    flat, logits = np.concatenate(parts), []
    for start in range(0, len(flat), size):
        batch = flat[start:start + size]
        full = np.concatenate([batch, np.repeat(batch[:1], size - len(batch), axis=0)])
        logits.append(model(torch.from_numpy(full).to(device)).cpu().numpy()[:len(batch)])
    return (np.bincount(owner, np.concatenate(logits)) / np.bincount(owner)).tolist()


def run(name: str, source: str, extra: str, fold: int) -> dict:
    started, spec = time.time(), SETTINGS[name]
    device = "cuda"
    seed = CONFIG["seed"] + fold
    torch.manual_seed(seed)
    rows = circor_split()[0]
    folds = fold_of(rows)
    fit = [r for r in rows if folds[r["patient"]] != fold]
    held = [r for r in rows if folds[r["patient"]] == fold]
    outside = physionet()
    outside_held = [r for i, r in enumerate(outside) if i % 5 == fold]
    heart = source == "heart"
    main = Sampler(fit, signals(fit, heart), seed)
    side = None
    if extra.startswith("physionet"):
        side_rows = [r for i, r in enumerate(outside) if i % 5 != fold]
        side = Sampler(side_rows, signals(side_rows), seed)
    lungs = [load_mono(f, RATE)[:60 * RATE] for f in lung_files("train")] if extra.endswith("lung") else []
    lung_rng = random.Random(seed)
    model = build(name).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=spec["rate"], weight_decay=spec["decay"])
    steps = WINDOWS_PER_EPOCH // spec["batch"] * spec["epochs"]
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, spec["rate"], total_steps=steps, pct_start=0.1)
    loss_of = torch.nn.BCEWithLogitsLoss()
    model.train()
    for step in range(steps):
        x, y = main.draw(spec["batch"])
        if side and step % 3 == 2:  # one batch in three
            x, y = side.draw(spec["batch"])
        if lungs:
            for n in range(0, len(x), 4):  # half of the windows: one murmur and one normal of every four
                for k in (n, n + 1):
                    sound = lung_rng.choice(lungs)
                    start = lung_rng.randrange(max(1, len(sound) - WINDOW + 1))
                    x[k] = mixed(x[k], sound[start:start + WINDOW], lung_rng.uniform(-20, 3))
        x, y = augment(torch.from_numpy(x).to(device)), torch.from_numpy(y).to(device)
        loss = loss_of(model(x), y * 0.95 + 0.025)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        optimizer.step()
        schedule.step()
        if step % 300 == 299:
            print(name, source, extra, fold, f"step {step + 1}/{steps}, {time.time() - started:.0f} s, loss {loss.item():.3f}", file=sys.stderr, flush=True)
    scores = score(model, signals(held, heart), device)
    result = {"candidate": name, "input": source, "extra": extra, "fold": fold, "seconds": 0,
              "rows": [[r["patient"], r["file"].replace("\\", "/").rsplit("/", 1)[1], r["label"], s] for r, s in zip(held, scores)],
              "auroc": roc_auc_score([r["label"] for r in held], scores)}
    if not heart:
        side_scores = score(model, signals(outside_held), device)
        result["physionet"] = [[r["source"], r["label"], s] for r, s in zip(outside_held, side_scores)]
        result["physionet_auroc"] = roc_auc_score([r["label"] for r in outside_held], side_scores)
    result["seconds"] = round(time.time() - started)
    folder = WORK / "runs" / f"{name}-{source}-{extra}"
    folder.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), folder / f"fold{fold}.pt")
    (folder / f"fold{fold}.json").write_text(json.dumps(result))
    return result


if __name__ == "__main__":
    for spec in sys.argv[1:]:
        candidate, track, more = spec.split("-")
        for number in range(CONFIG["patients"]["folds"]):
            if not (WORK / "runs" / spec / f"fold{number}.json").exists():
                out = run(candidate, track, more, number)
                print({k: v for k, v in out.items() if k not in ("rows", "physionet")}, flush=True)
