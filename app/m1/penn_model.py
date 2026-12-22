"""PENN in the worker: heart and lung separation by Wang et al. (2026), with credit to the authors.

Source: https://github.com/HsiWu/PENN-for-chest-sound-separation. Its Module.py and weight file are kept on the
server (STETHOFUSE_PENN_DIR), not in this repository. The outputs are limited to the bands the method was
tested with (heart below 250 Hz, lung 60-1200 Hz). The lung output is three parts PENN's lung and one part the
band-filtered recording: more of the recording keeps more breath detail but also more heartbeat. A start that is
louder than the rest, from placing the stethoscope, is turned down in both outputs (docs/SOUND_CLEANUP.md).
"""
from __future__ import annotations

import io
import math
import platform
import time
import types
import warnings
from pathlib import Path

import numpy as np
import scipy
import torch
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, istft, sosfiltfilt, stft
from scipy.signal.windows import tukey

from .frozen_model import FrozenSeparator, digest
from .ml_contract import (PENN_MODEL_VERSION, PENN_MODULE_SHA256, PENN_WEIGHTS_NAME, PENN_WEIGHTS_SHA256,
                          ProcessingError)

RATE = 4000
BANDS = {"heart": butter(4, 250, "low", fs=RATE, output="sos"), "lung": butter(4, [60, 1200], "band", fs=RATE, output="sos")}
SIZE, EDGE = 512 * 50 + 150, 200  # PENN's training segment and the faded edge between segments
# Segments overlap by 1/8 with a flat-topped fade: as good as PENN's own 1/2 overlap on 90 validation
# mixtures (+0.002 dB) and 1.65 times faster, so a two-minute recording fits the processing-time limit.
HOP = SIZE * 7 // 8
WEIGHT = tukey(SIZE, 0.25) + 1e-3
WEIGHT[:EDGE] = WEIGHT[-EDGE:] = 0
STFT = {"fs": RATE, "nperseg": 200, "noverlap": 150}
LUNG_MIX = 0.25  # share of the band-filtered recording in the lung output
START = 3 * RATE  # placing the stethoscope is heard in the first seconds


def calm_start(signal: np.ndarray) -> np.ndarray:
    """Hold a start that is twice as loud as the loud parts after it to their level. Nothing is cut or moved."""
    if len(signal) < START + 2 * RATE:
        return signal
    level = np.sqrt(uniform_filter1d(signal ** 2, RATE // 20).clip(0))
    usual = np.percentile(level[START:], 95)
    if usual == 0 or level[:START].max() <= 2 * usual:
        return signal
    fade = np.clip(np.arange(START, 0, -1) / (RATE // 4), 0, 1)  # back to no change before the start ends
    gain = np.minimum(1, usual / np.maximum(level[:START], usual)) ** fade
    return np.concatenate([signal[:START] * gain, signal[START:]])


class PennSeparator:
    decode = staticmethod(FrozenSeparator.decode)

    def __init__(self, folder: Path):
        started = time.perf_counter()
        try:
            module_bytes = (folder / "Module.py").read_bytes()
            weights_bytes = (folder / PENN_WEIGHTS_NAME).read_bytes()
        except OSError:
            raise ProcessingError("model_artifact_unavailable") from None
        if digest(module_bytes) != PENN_MODULE_SHA256 or digest(weights_bytes) != PENN_WEIGHTS_SHA256:
            raise ProcessingError("model_artifact_hash_mismatch")
        torch.set_num_threads(2)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        try:
            module = types.ModuleType("penn_module")
            exec(compile(module_bytes, "penn/Module.py", "exec"), module.__dict__)  # the hash-checked bytes only
            self.model = module.DualTrans_Decoder(64, 3, 16, 128, "Dual", device="cpu", dual_decoder=False)
            state = torch.load(io.BytesIO(weights_bytes), map_location="cpu", weights_only=True)["model_state_dict"]
            self.model.load_state_dict(state, strict=True)
            self.model.eval()
            self.model.requires_grad_(False)
        except Exception:
            raise ProcessingError("model_load_failed") from None
        index = torch.arange(256)
        self.time_mask = (index[:, None] - index[None]).abs() > 128
        self.frequency_mask = torch.zeros(51, 51, dtype=torch.bool)
        self.environment = {"python": platform.python_version(), "torch": torch.__version__,
                            "numpy": np.__version__, "scipy": scipy.__version__, "device": "cpu"}
        self.load_seconds = time.perf_counter() - started
        self.load_count = 1

    def _segment(self, signal: np.ndarray) -> np.ndarray:
        spectrum = stft(signal, boundary=None, padded=False, **STFT)[2]
        parts = torch.from_numpy(np.stack((spectrum.real, spectrum.imag))[:, :51]).float()
        out = self.model(parts, self.time_mask, self.frequency_mask)[1].numpy()
        heart, lung = np.zeros_like(spectrum), spectrum.copy()
        heart[:51], lung[:51] = out[0] + 1j * out[1], out[2] + 1j * out[3]
        with warnings.catch_warnings():  # segment edges have zero weight, so the NOLA edge warning does not matter
            warnings.simplefilter("ignore", UserWarning)
            return np.stack([istft(part, boundary=False, **STFT)[1] for part in (heart, lung)])

    def separate(self, canonical: np.ndarray) -> tuple[np.ndarray, float]:
        started = time.perf_counter()
        try:
            mixture = np.asarray(canonical, dtype=np.float64)
            spread = mixture.std()
            if spread == 0:
                return np.zeros((2, len(mixture)), dtype=np.float32), time.perf_counter() - started
            # PENN was trained on the sum of two unit-variance sources; the outputs get the input's scale back.
            scaled = (mixture - mixture.mean()) * (math.sqrt(2) / spread)
            padded = np.pad(scaled, EDGE, mode="reflect" if len(scaled) > EDGE else "constant")
            length = padded.size
            padded = np.pad(padded, (0, max(0, SIZE - length)))
            starts = sorted({*range(0, padded.size - SIZE + 1, HOP), padded.size - SIZE})
            total, cover = np.zeros((2, padded.size)), np.zeros(padded.size)
            with torch.inference_mode():
                for start in starts:
                    total[:, start:start + SIZE] += self._segment(padded[start:start + SIZE]) * WEIGHT
                    cover[start:start + SIZE] += WEIGHT
            sources = (total / np.maximum(cover, 1e-12))[:, EDGE:EDGE + len(mixture)] * (spread / math.sqrt(2))
            heart = sosfiltfilt(BANDS["heart"], sources[0])
            plain, lung = sosfiltfilt(BANDS["lung"], mixture - mixture.mean()), sosfiltfilt(BANDS["lung"], sources[1])
            size = np.linalg.norm(lung)
            # Weights on signals of equal length (norm), at the band-filtered recording's level.
            lung = LUNG_MIX * plain + (1 - LUNG_MIX) * lung * (np.linalg.norm(plain) / size) if size > 0 else plain
            output = np.stack([calm_start(heart), calm_start(lung)]).astype(np.float32)
            if output.shape != (2, len(mixture)) or not np.isfinite(output).all():
                raise ValueError("Invalid output")
        except Exception:
            raise ProcessingError("inference_failed") from None
        return output, time.perf_counter() - started

    def provenance(self) -> dict:
        return {"model_name": "PENN (Wang et al., 2026)", "model_version": PENN_MODEL_VERSION,
                "model_source": "https://github.com/HsiWu/PENN-for-chest-sound-separation",
                "model_module_sha256": PENN_MODULE_SHA256, "checkpoint_sha256": PENN_WEIGHTS_SHA256,
                "sample_rate": RATE, "inference_window_samples": SIZE, "inference_hop_samples": HOP,
                "output_bands_hz": {"heart": [None, 250], "lung": [60, 1200]},
                "lung_output": {"band_filtered_recording": LUNG_MIX, "penn_lung": 1 - LUNG_MIX},
                "loud_start": "first 3 seconds held to the level of the rest when more than twice as loud",
                "output_semantic_order": ["heart", "lung"], "runtime_device": "cpu",
                "output_format": "WAV IEEE float32 little-endian; mono; 4000 Hz; input scale; no clipping",
                "environment": self.environment}
