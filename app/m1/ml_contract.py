"""Immutable application identity of the separators; no ML imports."""
import os

CONVTASNET_MODEL_VERSION = "stethofuse-tcn-small-hls-refit-waveform-v2"
ARCHITECTURE_VERSION = "stethofuse-convtasnet-4k-small-v1"
PARAMETER_COUNT = 171313
CHECKPOINT_SHA256 = "1f7e549ba53240bc085221e4eed1f935bb7c330e9a66cfab4c183c8f096c2658"
SPEC_SHA256 = "2573ae06b11aafc595a4cdb179e3ab0c9f7fbe37859863dcd36a5d8c70210b1b"
WORKER_VERSION = "stethofuse-local-cpu-worker-v1"


# PENN (Wang et al., 2026; github.com/HsiWu/PENN-for-chest-sound-separation). The authors' files are not in
# this repository; the server keeps them in STETHOFUSE_PENN_DIR and the worker checks these hashes first.
PENN_MODEL_VERSION = "penn-dual-trans-decoder-250hz-60hz"
PENN_MODULE_SHA256 = "dd40bfe0297e0d89f4cb214272730bd7fc6cac319dda571590121a95e8b781a4"
PENN_WEIGHTS_NAME = "model-Dual_Trans_Decoder-False-False-False-250Hz-60Hz"
PENN_WEIGHTS_SHA256 = "75229d1283b8f1c8c3ecb6b9f1abfe9a234c0b7d8fe25ae1c26342114c8c5c05"

# The website and the worker read the same setting, so both use the same model version for jobs.
SEPARATOR = os.environ.get("STETHOFUSE_SEPARATOR", "convtasnet")
if SEPARATOR not in ("convtasnet", "penn"):
    raise ValueError("STETHOFUSE_SEPARATOR must be convtasnet or penn")
MODEL_VERSION = PENN_MODEL_VERSION if SEPARATOR == "penn" else CONVTASNET_MODEL_VERSION


class ProcessingError(RuntimeError):
    """Safe stable code only; never a source path, token, or raw model exception."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code
