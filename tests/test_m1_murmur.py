"""Murmur finding: decision limits, window coverage and engine wiring. Random weights; not evidence of accuracy."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")
from app.m1.analysis_engine import AnalysisEngine, AnalysisError  # noqa: E402
from app.m1.murmur_model import RATE, WINDOW, MurmurModel, SmallCnn, windows  # noqa: E402


@pytest.fixture(scope="module")
def model():
    torch.manual_seed(1)
    weights = {f"fold{i}.{k}": v for i in range(2) for k, v in SmallCnn().state_dict().items()}
    return MurmurModel(weights, present=1.0, absent=-1.0)


@pytest.fixture
def engine(model):
    engine = object.__new__(AnalysisEngine)
    engine.loaded = {"heart": model}
    return engine


def noise(seconds):
    return np.random.default_rng(3).normal(size=int(seconds * RATE)).astype(np.float32)


def test_limits_give_three_findings_and_must_be_ordered(model):
    assert [model.finding(v) for v in (1.0, 0.99, -1.0, -1.01)] == ["present", "uncertain", "uncertain", "absent"]
    with pytest.raises(ValueError):
        MurmurModel({f"a.{k}": v for k, v in SmallCnn().state_dict().items()}, present=-1.0, absent=1.0)
    with pytest.raises(ValueError):
        MurmurModel({}, present=1.0, absent=-1.0)


def test_windows_reach_the_last_sample():
    starts, framed = windows(np.arange(WINDOW + 1))
    assert starts == [0, 1] and framed[-1, -1] == WINDOW
    assert windows(np.arange(3.0))[1].shape == (1, WINDOW)


def test_loudness_does_not_change_the_score(model):
    quiet, loud = model.scores(noise(6) * 1e-3)[1], model.scores(noise(6))[1]
    assert np.allclose(quiet, loud, atol=1e-3)


def test_recording_finding_uses_the_mean_of_all_windows(engine, monkeypatch):
    monkeypatch.setattr(type(engine.loaded["heart"]), "scores", lambda self, signal: ([0, 10000], np.array([3.0, 0.5])))
    finding, rows = engine.murmur(noise(8), RATE)
    assert finding == "present"  # mean 1.75
    assert [r["finding"] for r in rows] == ["present", "uncertain"]
    assert all(abs(sum(r["scores"]) - 1) < 1e-6 for r in rows)


@pytest.mark.parametrize("signal", [noise(4.9), np.zeros(8 * RATE, dtype=np.float32)])
def test_short_or_silent_recordings_get_no_murmur_statement(engine, signal):
    assert engine.murmur(signal, RATE) == ("uncertain", [])


@pytest.mark.parametrize("signal,rate", [(np.array([np.nan] * 30000), RATE), (np.zeros((2, 30000)), RATE), (noise(8), 16000)])
def test_invalid_audio_is_refused(engine, signal, rate):
    with pytest.raises(AnalysisError):
        engine.murmur(signal, rate)
