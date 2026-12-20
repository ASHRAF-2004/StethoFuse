# Separation trained on patient recordings

Status: declared 21 December 2026. Results are added only from the evidence files named below.

## Why

The live model was trained and tested on manikin sounds (HLS-CMDS). A comparison on
21 December 2026 showed it does almost nothing on real patient recordings. On normal,
unfiltered mixtures it scored below a plain frequency filter, and so did not help the user.

The earlier external pilot (`EXTERNAL_PRETRAINING_PILOT.md`) trained for 2,304 updates on
patient sounds and was rejected because it did not improve manikin scores. This protocol
changes the question: the model must work on patient sounds, and must not lose on manikin sounds.

## Method

All rules are in `research/configs/patient_separation_v1.json`, committed before training.

- Input: the unfiltered sum of one heart recording and one lung recording, like a real upload.
- Outputs: heart (below 250 Hz), lung (60-1200 Hz) and the rest. They always add up to the input.
- Each dataset has one role: training, validation or final test.
- At most three versions are trained. Validation picks one.
- The final test opens once, only for a version that passed validation.
- If any pass mark fails, the live model stays.

## Run

The datasets stay in `OwnerRelease`, outside Git. Decoded audio and checkpoints are written
to `OwnerRelease/patient-separation-v1`. Training resumes from its last checkpoint.

```text
python -m research.patient_separation.run prepare
python -m research.patient_separation.run train small
python -m research.patient_separation.run train large
python -m research.patient_separation.run validate --current <live checkpoint> --penn <folder>
python -m research.patient_separation.run final --current <live checkpoint> --penn <folder>
```

Add `--device cuda` to `train` to use a GPU. AMD cards on Windows need AMD's ROCm build of
PyTorch (tested with 2.9.1+rocm7.2.1 on a Radeon RX 9060 XT). Each run records its device.

On 21 December 2026 the first processor runs (small at step 9,000, large at step 3,000) were
stopped and restarted from step 0 on the GPU, because the GPU trains about 7 to 9 times faster.
The rules and data did not change, and no validation decision had been made. The stopped runs
are kept in `OwnerRelease/patient-separation-v1/stopped-cpu-20261221`.

PENN is a published comparator without a licence. Its files stay outside this repository and
cannot be used in the application.

## Evidence

- `research/evidence/patient_separation_data_v1.json`: accepted and rejected recordings.
- `research/evidence/patient_separation_validation_v1.json`: validation scores and decision.
- `research/evidence/patient_separation_final_v1.json`: final test, if it was opened.

## Limits

Patient recordings are dominated by one source but are not clean references, and every scored
mixture is made by computer. Passing does not show that the model works on real simultaneous
chest recordings, and it is not clinical evidence.
