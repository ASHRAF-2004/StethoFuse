"""Contract tests for the patient-sound separation protocol. Synthetic audio only."""
from __future__ import annotations

import json

import numpy as np
import pytest

from research.patient_separation import data

CONFIG = data.load_config()
RATE = CONFIG["sample_rate_hz"]


def recording(seed: int, source: str, seconds: float = 10.0):
    raw = np.random.default_rng(seed).standard_normal(int(seconds * RATE)).astype(np.float32) * 0.1
    return raw, data.band_limit(raw, source, CONFIG)


def test_each_dataset_has_one_role():
    names = [name for role in CONFIG["datasets"].values() for rows in role.values() for name in rows]
    assert len(names) == len(set(names))


def test_manikin_splits_do_not_overlap():
    splits = [CONFIG["manikin"][key] for key in ("train_split", "monitor_split", "final_test_split")]
    ids = [name for split in splits for rows in data.manikin_recordings(CONFIG, split).values() for name, _ in rows]
    assert len(ids) == len(set(ids)) == 100


def test_mix_level_and_targets():
    heart, lung = recording(1, "heart"), recording(2, "lung")
    mixture, targets = data.mix(heart, lung, 5.0)
    assert np.abs(mixture).max() == pytest.approx(1.0)
    gain = data.rms(heart[0]) / data.rms(lung[0]) * 10 ** (5 / 20)
    peak = np.abs(heart[0] + gain * lung[0]).max()
    # The targets are the band-limited parts of exactly what was mixed.
    np.testing.assert_allclose(targets[0], heart[1] / peak, atol=1e-6)
    np.testing.assert_allclose(targets[1], gain * lung[1] / peak, atol=1e-6)


def test_quality_rules():
    raw, band = recording(3, "lung")
    assert data.quality_problem(raw, band, CONFIG) is None
    assert data.quality_problem(raw[:RATE], band[:RATE], CONFIG) == "too short"
    assert data.quality_problem(raw * 0, band * 0, CONFIG) == "silent or invalid"
    assert data.quality_problem(np.clip(raw, -0.05, 0.05), band, CONFIG) == "clipped"
    assert data.quality_problem(raw, band * 1e-4, CONFIG) == "no sound in band"


def make_store(folder, source, count, dataset):
    folder.mkdir(parents=True)
    rows, parts, offset = [], [], 0
    for i in range(count):
        parts.append(recording(i + (100 if source == "lung" else 0), source))
        rows.append({"dataset": dataset, "subject": f"p{i}", "recording": f"r{i}", "offset": offset,
                     "samples": parts[-1][0].size, "sha256": str(i)})
        offset += parts[-1][0].size
    for k, name in enumerate(("raw", "band")):
        np.concatenate([part[k] for part in parts]).tofile(folder / f"{name}.f32")
    (folder / "index.json").write_text(json.dumps({"recordings": rows}))


@pytest.mark.parametrize("eq_db", [0, 6])
def test_batches_repeat_for_the_same_step(tmp_path, monkeypatch, eq_db):
    monkeypatch.setattr(data, "work_dir", lambda config: tmp_path)
    for role in ("train", "manikin_train"):
        for source in data.SOURCES:
            make_store(tmp_path / f"{role}-{source}", source, 3, role)
    first, second = (data.Sampler(CONFIG, eq_db).batch(7) for _ in range(2))
    np.testing.assert_array_equal(first[0], second[0])
    assert first[0].shape == (8, 32000) and first[1].shape == (8, 2, 32000)
    assert not np.array_equal(first[0], data.Sampler(CONFIG, eq_db).batch(8)[0])


def test_scoring():
    heart, lung = recording(4, "heart"), recording(5, "lung")
    table = data.score(lambda mixture: (mixture, mixture), [("a|b", heart, lung)], CONFIG)
    # Louder lung: the plain filter scores worse on heart and better on lung.
    assert table.shape == (1, 3, 2)
    assert np.all(np.diff(table[0, :, 0]) < 0) and np.all(np.diff(table[0, :, 1]) > 0)
    assert data.si_sdr(heart[0] * 3, heart[0]) > 60


def tables(heart, lung, pairs=20):
    return np.broadcast_to(np.array([heart, lung], dtype=float), (pairs, 3, 2))


@pytest.mark.parametrize("new,penn,manikin_new,failed", [
    ((3.5, 7), (0, 0), (1, 1), None),
    ((2.5, 7), (0, 0), (1, 1), "mean_gain"),          # 2.75 dB on average
    ((1, 12), (0, 0), (1, 1), "each_source_gain"),    # heart gains only 1 dB
    ((3.5, 7), (6, 6), (1, 1), "beats_penn"),
    ((3.5, 7), (0, 0), (1, 0.4), "manikin_guard"),    # manikin lung lost 0.6 dB
])
def test_pass_marks(new, penn, manikin_new, failed):
    scores = {"new": tables(*new), "filter": tables(0, 4), "penn": tables(*penn)}
    result = data.decide(scores, {"new": tables(*manikin_new), "current": tables(1, 1)}, CONFIG)
    assert [name for name, ok in result["checks"].items() if not ok] == ([failed] if failed else [])
    assert result["passed"] is (failed is None)


def test_model_outputs_add_up_to_the_input():
    torch = pytest.importorskip("torch")
    pytest.importorskip("torchaudio")
    from research.patient_separation.model import PatientSeparator
    model = PatientSeparator(CONFIG["versions"]["small"]["profile"]).eval()
    mixture = torch.randn(2, 1, 4001)
    with torch.inference_mode():
        torch.testing.assert_close(model.all_outputs(mixture).sum(1, keepdim=True), mixture, atol=1e-4, rtol=0)
    assert model.separate_recording(torch.randn(60000)).shape == (2, 60000)
