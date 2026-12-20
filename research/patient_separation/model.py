"""Three-output Conv-TasNet (heart, lung, rest) with the live model's windowed inference."""
from __future__ import annotations

import torch
import torchaudio
from torch import nn

from app.ml.stethofuse_tcn import StethoFuseConvTasNet


class PatientSeparator(StethoFuseConvTasNet):
    """Reuses ``separate_recording``; the parent file is hash-locked by the live model and stays unchanged."""

    def __init__(self, profile: str) -> None:
        nn.Module.__init__(self)
        self.architecture_version = profile
        sizes = {key: value for key, value in self.profiles[profile].items() if key != "parameter_count"}
        self.separator = torchaudio.models.ConvTasNet(
            num_sources=3, enc_kernel_size=32, msk_kernel_size=3, msk_num_layers=8, msk_num_stacks=3,
            msk_activate="relu", **sizes)

    def all_outputs(self, mixture: torch.Tensor) -> torch.Tensor:
        length = mixture.shape[-1]
        raw = self.separator(torch.nn.functional.pad(mixture, (0, (-length) % self.stride)))[..., :length]
        return raw + (mixture - raw.sum(dim=1, keepdim=True)) / 3  # the three outputs always add up to the input

    def forward(self, mixture: torch.Tensor) -> torch.Tensor:
        return self.all_outputs(mixture)[:, :2]
