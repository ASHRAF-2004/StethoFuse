"""Murmur network trained for this project on CirCor patients (research/murmur, docs/MURMUR_FINDING.md).

Several copies, each trained on a different part of the training patients, look at 5-second windows of the recording.
The mean score of all windows and copies is compared with two limits that were fixed on training patients.
"""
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
        frames = x.unfold(-1, N_FFT, STEP) * self.window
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


def windows(signal: np.ndarray) -> tuple[list[int], np.ndarray]:
    """Starts and samples of all 5-second windows, 2.5 s apart; the last one ends at the end.
    Short recordings repeat to fill one window."""
    signal = np.asarray(signal, dtype=np.float32)
    if len(signal) < WINDOW:
        signal = np.tile(signal, math.ceil(WINDOW / max(1, len(signal))))[:WINDOW]
    starts = sorted({*range(0, len(signal) - WINDOW + 1, HOP), len(signal) - WINDOW})
    return starts, np.stack([signal[s:s + WINDOW] for s in starts])


class MurmurModel:
    def __init__(self, weights: dict[str, torch.Tensor], present: float, absent: float):
        """weights: "<copy>.<parameter>" for every copy; present and absent: mean-score limits."""
        if not absent <= present:
            raise ValueError("invalid_murmur_limits")
        self.present, self.absent, self.copies = present, absent, []
        for name in sorted({key.split(".", 1)[0] for key in weights}):
            network = SmallCnn()
            network.load_state_dict({k.split(".", 1)[1]: v for k, v in weights.items() if k.startswith(name + ".")}, strict=True)
            self.copies.append(network.eval().requires_grad_(False))
        if not self.copies:
            raise ValueError("missing_murmur_weights")

    def finding(self, score: float) -> str:
        return "present" if score >= self.present else "absent" if score < self.absent else "uncertain"

    def scores(self, signal: np.ndarray) -> tuple[list[int], np.ndarray]:
        """Start sample and mean score of every window."""
        starts, framed = windows(signal)
        with torch.inference_mode():
            batches = [torch.from_numpy(framed[i:i + 16]) for i in range(0, len(framed), 16)]
            values = [torch.stack([net(batch) for net in self.copies]).mean(dim=0) for batch in batches]
        return starts, torch.cat(values).numpy()
