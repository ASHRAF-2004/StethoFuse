"""The larger candidate. The small network is the app's own module, so training and the app cannot differ."""
from __future__ import annotations

import torch
from torch import nn

from app.m1.murmur_model import HOP, RATE, WINDOW, SmallCnn, windows  # noqa: F401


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
        x = x / (x.std(dim=1, keepdim=True) + 1e-8) * 0.05
        spectrum = torch.fft.rfft(x)  # exact 4x upsampling to the network's 16 kHz
        wide = torch.fft.irfft(nn.functional.pad(spectrum, (0, x.shape[1] * 2 + 1 - spectrum.shape[1])), n=4 * x.shape[1]) * 4
        return self.head(self.body.embed(wide))[:, 0]
