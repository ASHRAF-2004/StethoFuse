"""The two candidate networks. Both take 5-second windows at 4 kHz and return one murmur logit per window."""
from __future__ import annotations

import math

import numpy as np
import torch
from torch import nn

RATE, WINDOW, HOP = 4000, 20000, 10000
N_FFT, STEP, MELS, LOW_HZ, HIGH_HZ = 256, 64, 64, 25.0, 800.0


def mel_bank() -> torch.Tensor:
    def mel(hz): return 2595 * math.log10(1 + hz / 700)
    edges = 700 * (10 ** (np.linspace(mel(LOW_HZ), mel(HIGH_HZ), MELS + 2) / 2595) - 1)
    bins = np.fft.rfftfreq(N_FFT * 4, 1 / RATE)
    up = (bins[None] - edges[:-2, None]) / (edges[1:-1] - edges[:-2])[:, None]
    down = (edges[2:, None] - bins[None]) / (edges[2:] - edges[1:-1])[:, None]
    bank = np.maximum(0, np.minimum(up, down))
    return torch.tensor(bank / bank.sum(axis=1, keepdims=True), dtype=torch.float32)


class LogMel(nn.Module):
    """Log-mel picture of each window, scaled per window so the recording level does not matter."""
    def __init__(self):
        super().__init__()
        self.register_buffer("bank", mel_bank(), persistent=False)
        self.register_buffer("window", torch.hann_window(N_FFT), persistent=False)

    def forward(self, x):
        with torch.autocast(x.device.type, enabled=False):  # full precision; only the network may use half precision
            frames = x.float().unfold(-1, N_FFT, STEP) * self.window
            power = torch.fft.rfft(frames, n=N_FFT * 4).abs().pow(2)
            value = torch.log(power @ self.bank.T + 1e-6 * power.mean(dim=(-1, -2), keepdim=True) + 1e-12).transpose(1, 2)
            return (value - value.mean(dim=(-1, -2), keepdim=True)) / (value.std(dim=(-1, -2), keepdim=True) + 1e-5)


class SmallCnn(nn.Module):
    def __init__(self, widths=(32, 64, 128, 192)):
        super().__init__()
        self.features = LogMel()
        layers, previous = [], 1
        for width in widths:
            layers += [nn.Conv2d(previous, width, 3, padding=1, bias=False), nn.BatchNorm2d(width), nn.ReLU(),
                       nn.Conv2d(width, width, 3, padding=1, bias=False), nn.BatchNorm2d(width), nn.ReLU(), nn.MaxPool2d(2)]
            previous = width
        self.body = nn.Sequential(*layers)
        self.head = nn.Sequential(nn.Dropout(0.4), nn.Linear(2 * previous, 1))

    def classify(self, picture):
        x = self.body(picture[:, None]).mean(dim=2)
        return self.head(torch.cat([x.mean(dim=2), x.amax(dim=2)], dim=1))[:, 0]

    def forward(self, x):
        return self.classify(self.features(x))


class FineTunedCnn14(nn.Module):
    """PANNs CNN14 (Kong et al.) with a new one-value head."""
    def __init__(self, checkpoint=None):
        super().__init__()
        from research.clinical.embeddings import NUMPY_ARRAY_GLOBALS, Cnn14
        self.body = Cnn14(16000, 512, 160, 64, 50, 8000)
        if checkpoint:
            with torch.serialization.safe_globals(NUMPY_ARRAY_GLOBALS):
                self.body.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True)["model"], strict=True)
        self.head = nn.Sequential(nn.Dropout(0.4), nn.Linear(2048, 1))

    def forward(self, x):
        with torch.autocast(x.device.type, enabled=False):
            x = x / (x.std(dim=1, keepdim=True) + 1e-8) * 0.05
            spectrum = torch.fft.rfft(x)  # exact 4x upsampling to the network's 16 kHz
            wide = torch.fft.irfft(nn.functional.pad(spectrum, (0, x.shape[1] * 2 + 1 - spectrum.shape[1])), n=4 * x.shape[1]) * 4
            picture = self.body.logmel_extractor(self.body.spectrogram_extractor(wide))
        return self.head(self.body.embed_picture(picture))[:, 0]


def windows(signal: np.ndarray) -> np.ndarray:
    """All 5-second windows, 2.5 s apart; the last one ends at the end. Short recordings repeat to fill one window."""
    signal = np.asarray(signal, dtype=np.float32)
    if len(signal) < WINDOW:
        signal = np.tile(signal, math.ceil(WINDOW / max(1, len(signal))))[:WINDOW]
    starts = sorted({*range(0, len(signal) - WINDOW + 1, HOP), len(signal) - WINDOW})
    return np.stack([signal[s:s + WINDOW] for s in starts])
