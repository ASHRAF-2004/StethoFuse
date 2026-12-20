"""Prepare data, train a declared version, validate, and open the final test once.

    python -m research.patient_separation.run prepare
    python -m research.patient_separation.run train small
    python -m research.patient_separation.run validate --current <endpoint.pt> --penn <folder>
    python -m research.patient_separation.run final --current <endpoint.pt> --penn <folder>
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
import subprocess
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

from app.ml.stethofuse_tcn import StethoFuseConvTasNet
from app.ml.training_objective import fixed_label_loss

from . import data
from .model import PatientSeparator

EVIDENCE = data.REPO_ROOT / "research/evidence"
VALIDATION = EVIDENCE / "patient_separation_validation_v1.json"


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8", newline="\n")


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def provenance(device: str = "cpu") -> dict:
    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], cwd=data.REPO_ROOT, text=True).strip()
    if git("status", "--porcelain", "--", "research/patient_separation", "research/configs/patient_separation_v1.json", "app/ml"):
        raise SystemExit("Commit the code and config first, so the run can be traced.")
    return {"utc": datetime.now(timezone.utc).isoformat(), "commit": git("rev-parse", "HEAD"),
            "config_sha256": data.config_sha256(), "torch": str(torch.__version__), "numpy": np.__version__, "device": device}


# ----- methods ----------------------------------------------------------------

def separator(model: StethoFuseConvTasNet):
    model.eval()
    device = next(model.parameters()).device
    return lambda mixture: model.separate_recording(torch.from_numpy(mixture).to(device)).cpu().numpy()


def load_new(path: Path):
    state = torch.load(path, map_location="cpu", weights_only=True)
    model = PatientSeparator(state["profile"])
    model.load_state_dict(state["model"])
    return separator(model)


def load_current(path: Path):
    specification = (data.REPO_ROOT / "research/configs/final_separator_v2.json").read_text(encoding="utf-8")
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() not in specification:
        raise SystemExit("This is not the live model's checkpoint.")
    state = torch.load(io.BytesIO(payload), map_location="cpu", weights_only=False)  # owner-made file, hash checked above
    model = StethoFuseConvTasNet(state["architecture_version"])
    model.load_state_dict(state["state_dict"])
    return separator(model)


def load_penn(folder: Path):
    """PENN (github.com/HsiWu/PENN-for-chest-sound-separation) has no licence, so its files stay outside this repository."""
    from scipy.signal import istft, stft
    spec = importlib.util.spec_from_file_location("penn_module", folder / "Module.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    model = module.DualTrans_Decoder(64, 3, 16, 128, "Dual", device="cpu", dual_decoder=False)
    weights = zipfile.ZipFile(folder / "models.zip").read("models/model-Dual_Trans_Decoder-False-False-False-250Hz-60Hz")
    model.load_state_dict(torch.load(io.BytesIO(weights), map_location="cpu", weights_only=True)["model_state_dict"])
    model.eval()
    size, edge, kwargs = 512 * 50 + 150, 200, {"fs": 4000, "nperseg": 200, "noverlap": 150}
    index = torch.arange(256)
    time_mask, frequency_mask = (index[:, None] - index[None]).abs() > 128, torch.zeros(51, 51, dtype=torch.bool)

    def segment(signal: np.ndarray) -> np.ndarray:
        spectrum = stft(signal, boundary=None, padded=False, **kwargs)[2]
        with torch.inference_mode():
            parts = torch.from_numpy(np.stack((spectrum.real, spectrum.imag))[:, :51]).float()
            out = model(parts, time_mask, frequency_mask)[1].numpy()
        heart, lung = np.zeros_like(spectrum), spectrum.copy()
        heart[:51], lung[:51] = out[0] + 1j * out[1], out[2] + 1j * out[3]
        return np.stack([istft(part, boundary=False, **kwargs)[1] for part in (heart, lung)])

    def separate(mixture: np.ndarray) -> np.ndarray:
        # Its training mixtures are the sum of two unit-variance sources.
        scaled = (mixture - mixture.mean()) * (math.sqrt(2) / mixture.std())
        padded = np.pad(scaled, edge, mode="reflect").astype(np.float64)
        starts = sorted({*range(0, padded.size - size + 1, size // 2), padded.size - size})
        weight = np.hanning(size) + 1e-3
        weight[:edge] = weight[-edge:] = 0
        total, cover = np.zeros((2, padded.size)), np.zeros(padded.size)
        for start in starts:
            total[:, start:start + size] += segment(padded[start:start + size]) * weight
            cover[start:start + size] += weight
        return (total / np.maximum(cover, 1e-12))[:, edge:-edge]
    return separate


def keep_mixture(mixture: np.ndarray):
    return mixture, mixture  # scoring applies the bands, so this is the plain frequency filter


# ----- commands ---------------------------------------------------------------

def train(version: str, config: dict, threads: int, device: str = "cpu") -> None:
    torch.set_num_threads(threads)
    choice = config["versions"][version]
    settings = {**config["training"], "steps": choice.get("steps", config["training"]["steps"])}
    profile = choice["profile"]
    if version == "third":
        validation = json.loads(VALIDATION.read_text(encoding="utf-8"))
        if validation["decision"]["passed"]:
            raise SystemExit("The third version is only for when the first two fail validation.")
        profile = config["versions"][validation["selected"]["version"]]["profile"]
    folder = data.work_dir(config) / "runs" / version
    folder.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(settings["seed"])
    model, run = PatientSeparator(profile).to(device), provenance(device)
    optimiser = torch.optim.AdamW(model.parameters(), lr=settings["learning_rate"], weight_decay=settings["weight_decay"])
    sampler, pairs = data.Sampler(config, choice["random_eq_db"]), data.evaluation_pairs(config, "validation")
    baseline = float(data.score(keep_mixture, pairs, config).mean())
    step, best, history, losses = 0, -math.inf, [], []
    last = folder / "last.pt"
    if last.exists():
        state = torch.load(last, map_location="cpu", weights_only=True)
        if state["config_sha256"] != run["config_sha256"]:
            raise SystemExit("The config changed since this run started; a run is never continued under new rules.")
        model.load_state_dict(state["model"])
        optimiser.load_state_dict(state["optimiser"])
        step, best, history = state["step"], state["best"], state["history"]
    low, high, warmup, started = settings["final_learning_rate"], settings["learning_rate"], settings["warmup_steps"], time.time()
    model.train()
    while step < settings["steps"]:
        progress = max(0.0, (step - warmup) / (settings["steps"] - warmup))
        rate = (low + (high - low) * (1 + math.cos(math.pi * progress)) / 2) * min(1.0, (step + 1) / warmup)
        for group in optimiser.param_groups:
            group["lr"] = rate
        mixture, targets = (torch.from_numpy(x).to(device) for x in sampler.batch(step))
        loss = fixed_label_loss(model(mixture[:, None]), targets)
        if not torch.isfinite(loss):
            raise RuntimeError(f"Loss is not finite at step {step}")
        optimiser.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), settings["clip_norm"])
        optimiser.step()
        losses.append(float(loss.detach()))
        step += 1
        if step % settings["validate_every"] == 0 or step == settings["steps"]:
            heart, lung = (float(x) for x in data.score(separator(model), pairs, config).mean(axis=(0, 1)))
            model.train()
            mean = (heart + lung) / 2
            history.append({"step": step, "loss": round(float(np.mean(losses)), 3), "heart": round(heart, 3), "lung": round(lung, 3),
                            "gain_over_filter": round(mean - baseline, 3), "minutes": round((time.time() - started) / 60, 1)})
            losses = []
            print(json.dumps(history[-1]), flush=True)
            if mean > best:
                best = mean
                torch.save({"profile": profile, "model": model.state_dict(), "step": step,
                            "validation_mean_db": mean, "run": run}, folder / "best.pt")
            temporary = folder / "last.tmp"
            torch.save({"model": model.state_dict(), "optimiser": optimiser.state_dict(), "step": step, "best": best,
                        "history": history, "config_sha256": run["config_sha256"]}, temporary)
            os.replace(temporary, last)
    write_json(folder / "history.json", {"run": run, "version": version, "profile": profile, "history": history})


def summary(scores: dict[str, np.ndarray]) -> dict:
    return {name: {source: round(float(value), 3) for source, value in zip(data.SOURCES, table.mean(axis=(0, 1)))}
            for name, table in scores.items()}


def compare(config: dict, role: str, manikin_role: str, new, args) -> tuple[dict, dict, dict]:
    methods = {"new": new, "filter": keep_mixture, "current": load_current(args.current)}
    pairs = data.evaluation_pairs(config, role)
    manikin_pairs = data.evaluation_pairs(config, manikin_role, every_pair=True)
    scores = {name: data.score(method, pairs, config) for name, method in {**methods, "penn": load_penn(args.penn)}.items()}
    manikin = {name: data.score(method, manikin_pairs, config) for name, method in methods.items()}
    return scores, manikin, {"pairs": len(pairs), "manikin_pairs": len(manikin_pairs), "levels_db": config["evaluation"]["levels_db"]}


def validate(config: dict, args) -> None:
    folders = [path.parent for path in data.work_dir(config).glob("runs/*/best.pt")]
    unfinished = [folder.name for folder in folders if not (folder / "history.json").exists()]
    if unfinished or not folders:
        raise SystemExit(f"Training is not finished: {unfinished or 'no runs'}")
    runs = {folder.name: torch.load(folder / "best.pt", map_location="cpu", weights_only=True) for folder in folders}
    version = max(runs, key=lambda name: runs[name]["validation_mean_db"])
    checkpoint = data.work_dir(config) / "runs" / version / "best.pt"
    scores, manikin, counts = compare(config, "validation", "manikin_monitor", load_new(checkpoint), args)
    write_json(VALIDATION, {
        "run": provenance(),
        "all_versions_mean_db": {name: round(run["validation_mean_db"], 3) for name, run in runs.items()},
        "selected": {"version": version, "step": runs[version]["step"], "sha256": file_sha256(checkpoint)},
        "counts": counts, "si_sdr_db": summary(scores), "manikin_si_sdr_db": summary(manikin),
        "manikin_note": "The current model trained on these manikin sounds and the new one did not, so the guard is decided on the final test only.",
        "decision": data.decide(scores, None, config)})
    print(VALIDATION.read_text(encoding="utf-8"))


def final(config: dict, args) -> None:
    target = EVIDENCE / "patient_separation_final_v1.json"
    opened = data.work_dir(config) / "final-test-opened.json"
    if target.exists() or opened.exists():
        raise SystemExit("The final test was already opened. It is used once.")
    validation = json.loads(VALIDATION.read_text(encoding="utf-8"))
    if not validation["decision"]["passed"]:
        raise SystemExit("Validation did not pass, so the final test stays closed.")
    chosen = validation["selected"]
    checkpoint = data.work_dir(config) / "runs" / chosen["version"] / "best.pt"
    if file_sha256(checkpoint) != chosen["sha256"]:
        raise SystemExit("The checkpoint is not the one that passed validation.")
    run = provenance()
    write_json(opened, run)
    quality = data.prepare(config, ["final_test"], {"manikin_final": config["manikin"]["final_test_split"]})
    scores, manikin, counts = compare(config, "final_test", "manikin_final", load_new(checkpoint), args)
    write_json(target, {"run": run, "selected": chosen, "data": quality, "counts": counts, "si_sdr_db": summary(scores),
                        "manikin_si_sdr_db": summary(manikin), "decision": data.decide(scores, manikin, config)})
    print(target.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    trainer = commands.add_parser("train")
    trainer.add_argument("version", choices=["small", "large", "third"])
    trainer.add_argument("--threads", type=int, default=3)
    trainer.add_argument("--device", default="cpu", help="cpu, or cuda for a GPU (AMD cards through ROCm)")
    for name in ("validate", "final"):
        command = commands.add_parser(name)
        command.add_argument("--current", type=Path, required=True, help="checkpoint of the live model")
        command.add_argument("--penn", type=Path, required=True, help="folder with PENN's Module.py and models.zip")
    args, config = parser.parse_args(), data.load_config()
    if args.command == "prepare":
        settings = config["manikin"]
        result = data.prepare(config, ["validation", "train"],
                              {"manikin_monitor": settings["monitor_split"], "manikin_train": settings["train_split"]})
        write_json(EVIDENCE / "patient_separation_data_v1.json", {"config_sha256": data.config_sha256(), "stores": result})
        print(json.dumps(result, indent=1))
    elif args.command == "train":
        train(args.version, config, args.threads, args.device)
    else:
        {"validate": validate, "final": final}[args.command](config, args)


if __name__ == "__main__":
    main()
