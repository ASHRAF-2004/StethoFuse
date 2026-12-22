"""Write the selected candidate as the app's model folder. usage: export RUN TARGET_FOLDER OLD_MODELS_FOLDER"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import torch
from safetensors.torch import save_file

from .data import CONFIG, ROOT, WORK
from .select import combine, summary


def main() -> None:
    run, target, old = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    weights = {}
    for fold in range(CONFIG["patients"]["folds"]):
        state = torch.load(WORK / "runs" / run / f"fold{fold}.pt", map_location="cpu", weights_only=True)
        weights.update({f"fold{fold}.{k}": v.contiguous() for k, v in state.items()})
    (target / "heart").mkdir(parents=True)
    save_file(weights, target / "heart/model.safetensors")
    digest = hashlib.sha256((target / "heart/model.safetensors").read_bytes()).hexdigest()
    limits = summary(combine([run]))
    manifest = json.loads((ROOT / "research/configs/acoustic_analysis_v1.json").read_text(encoding="utf-8"))
    manifest["version"] = "stethofuse-acoustic-analysis-v2"
    manifest["models"]["heart"] = {
        "id": "stethofuse/murmur-small-cnn", "revision": f"{CONFIG['protocol']}:{run}", "license": "Trained on CirCor (ODC-By 1.0) and PhysioNet 2016 (ODC-By 1.0)",
        "validation": "Tested once on patients never used for training, see docs/MURMUR_FINDING.md. Clinical performance is not established.",
        "limits": {"present": round(limits["present"], 6), "absent": round(limits["absent"], 6)},
        "files": {"model.safetensors": digest}, "weights_sha256": digest}
    shutil.copytree(old / "lung", target / "lung")
    text = json.dumps(manifest, indent=2) + "\n"
    (target / "manifest.json").write_text(text, encoding="utf-8", newline="\n")
    (ROOT / "research/configs/acoustic_analysis_v2.json").write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps(manifest["models"]["heart"], indent=1))


if __name__ == "__main__":
    main()
