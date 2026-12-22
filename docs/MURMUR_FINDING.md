# Murmur finding

The app says **"Murmur candidate"** when a small neural network, trained for this project, hears a
murmur in the original recording. Otherwise it says **"Needs listening review"**. It never says that there
is no murmur. It is not a diagnosis, and it has no clinical validation.

**Status:** live since 22 December 2026.

## Why it was replaced

The earlier heart model reported 0 of 60 murmurs and told 12 of those 60 patients "No clear murmur"
([check](ACOUSTIC_ANALYSIS.md#check-with-the-penn-separator-22-december-2026)). Its highest murmur score was 0.49;
the display rule needed 0.70.

## Model and data

- Input: the original recording. The separated heart track was worse (AUROC 0.83 against 0.96),
  because separation removes sound above 250 Hz.
- Five copies of an 840,993-parameter network, each trained on a different part of the training patients.
  They score 5-second windows; the mean score decides. Recordings under 5 seconds get no murmur statement.
- Training: 566 CirCor patients (2,014 recordings), PhysioNet 2016 normal/abnormal records as weak labels, and
  ICBHI lung recordings mixed in, because a loud lung sound hid murmurs.
- A larger pretrained network (PANNs CNN14) was worse (0.943 against 0.965) and was removed.

Rules, patients and pass limits were committed before the test: [protocol](../research/configs/murmur_finding_v2.json).
Patients linked by a second ID count as one patient.

## Test, run once on 22 December 2026

One recording per patient, none used for training. For a patient with a murmur it is the chest location where the
murmur is loudest, so expect fewer finds at other locations. "Lung sound added" mixes in an equally loud recording from
KAUH, a dataset that was not used for training.

| 50 patients with a murmur, 200 without | Limit | Result | With lung sound added |
| --- | ---: | ---: | ---: |
| AUROC (95% interval) | lower end 0.70 | 0.976 (0.953-0.993) | 0.974 (0.950-0.993) |
| Murmur patients shown "Murmur candidate" | at least 70% | 45 of 50 (90%) | 44 of 50 (88%) |
| Patients without a murmur shown "Murmur candidate" | at most 15% | 18 of 200 (9%) | 16 of 200 (8%) |

All eight limits passed. [Every test result](../research/evidence/murmur_finding_v2.json).

## Where it does not work well

- **Another stethoscope.** On BMD-HS (87 adults with valve disease, 21 without, another country and device) the
  score ranked patients well (AUROC 0.947), but only 97 of 696 recordings from patients with valve disease (14%)
  were shown "Murmur candidate". None of the 168 normal recordings was. Valve disease is only a stand-in for a
  murmur here.
- **No reassurance.** The tested version also had a "No clear murmur" statement. It would have been shown for 546 of
  those 696 recordings (78%). The limits did not cover this, so the statement was removed after the test. The rule for
  "Murmur candidate" is exactly the tested one.
- **Faint murmurs** are missed more often: the test found 22 of 26 grade I murmurs, and all 23 of grades II and III.
- CirCor patients are mostly children in Brazil, recorded with one stethoscope type. Expect missed murmurs elsewhere.

## Reproduce

Data stay outside Git. In order: `python -m research.murmur.data cache`, `research.murmur.train physionetlung`,
`research.murmur.select`, `research.murmur.export`. `research.murmur.evaluate` refuses to run twice.

Data: CirCor DigiScope 1.0.3 (Oliveira et al., 2022), PhysioNet/CinC Challenge 2016 (Liu et al., 2016),
ICBHI 2017 (Rocha et al., 2019), KAUH (Fraiwan et al., 2021), BMD-HS (Ali et al., 2026).
