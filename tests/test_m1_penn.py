"""PENN separator: refuses missing or changed files; with the real files (local only) it gives two finite outputs."""
import io
import os
import wave
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("torch")
from app.m1.ml_contract import PENN_WEIGHTS_NAME, ProcessingError
from app.m1.penn_model import START, PennSeparator, calm_start

PENN_DIR = os.environ.get("STETHOFUSE_PENN_DIR")  # PENN's files are not in the repository


def test_missing_files_are_refused(tmp_path):
    with pytest.raises(ProcessingError) as error:
        PennSeparator(tmp_path)
    assert error.value.code == "model_artifact_unavailable"


def test_changed_files_are_refused(tmp_path):
    (tmp_path / "Module.py").write_text("raise SystemExit('must never run')\n")
    (tmp_path / PENN_WEIGHTS_NAME).write_bytes(b"not the weights")
    with pytest.raises(ProcessingError) as error:
        PennSeparator(tmp_path)
    assert error.value.code == "model_artifact_hash_mismatch"


def wav(samples: np.ndarray, rate: int = 4000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1); out.setsampwidth(2); out.setframerate(rate)
        out.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return buffer.getvalue()


def test_only_a_loud_start_is_turned_down():
    steady = np.random.default_rng(1).normal(0, 0.05, 4000 * 12)
    assert calm_start(steady) is steady  # an ordinary start is not touched
    placed = steady.copy(); placed[:5000] *= 12
    calm = calm_start(placed)
    assert calm.shape == placed.shape and np.array_equal(calm[START:], placed[START:])
    assert calm[:4800].std() < 1.5 * steady.std() < placed[:4800].std()
    assert np.abs(np.diff(calm)).max() <= np.abs(np.diff(placed)).max()  # no click where the change ends
    for untouched in (placed[:START], np.zeros(4000 * 12)):  # too short to compare, and silent
        assert calm_start(untouched) is untouched


@pytest.mark.skipif(not PENN_DIR, reason="STETHOFUSE_PENN_DIR is not set")
def test_real_files_separate_into_bands():
    separator = PennSeparator(Path(PENN_DIR))
    rate, t = 4000, np.arange(4000 * 9) / 4000
    heart = np.sin(2 * np.pi * 60 * t) * (np.sin(2 * np.pi * 1.2 * t) > 0.6)
    lung = np.random.default_rng(0).normal(0, 0.1, t.size) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.25 * t))
    canonical, _ = separator.decode(wav(0.4 * heart + lung))
    output, _ = separator.separate(canonical)
    assert output.shape == (2, len(canonical)) and output.dtype == np.float32 and np.isfinite(output).all()
    spectrum = np.abs(np.fft.rfft(output, axis=1)) ** 2
    frequency = np.fft.rfftfreq(output.shape[1], 1 / rate)
    assert spectrum[0, frequency > 400].sum() < 0.01 * spectrum[0].sum()  # heart stays below 250 Hz
    assert spectrum[1, frequency > 1500].sum() < 0.01 * spectrum[1].sum()  # lung stays within 60-1200 Hz
    for seconds in (0.04, 0.7, 6.0):  # shorter than one PENN segment, and nearly empty
        short, _ = separator.decode(wav(lung[: int(seconds * rate)]))
        out, _ = separator.separate(short)
        assert out.shape == (2, len(short)) and np.isfinite(out).all()
    silent, _ = separator.decode(wav(np.zeros(2800)))
    assert not separator.separate(silent)[0].any()
