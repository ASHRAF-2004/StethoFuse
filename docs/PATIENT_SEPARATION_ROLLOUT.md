# Patient-sound separation: what changes after the result

Written on 21 December 2026, before the validation result was known. The validation and final
test decide between two outcomes. Nothing here is done until that decision exists.

- **Outcome A:** a new version passes validation and the final test. It replaces the live model.
- **Outcome B:** no version passes, or the final test fails. The live model stays.

## Application (outcome A only)

The live worker checks the exact model, its specification, its source files and its Python
packages before it runs. A new model therefore needs a new release, not only a new file.

| Area | File | Change |
|---|---|---|
| Model class | new `app/ml/patient_separator.py` | Copy of `research/patient_separation/model.py`, so the app never imports `research`. `app/ml/stethofuse_tcn.py` stays unchanged because the old model's hash depends on it. |
| Export | `research/patient_separation/run.py` | New `export` command: selected `best.pt` to `endpoint.pt` (`architecture_version`, `parameter_count`, `state_dict`) and a new specification JSON with the source hashes and the worker's package versions. |
| Model identity | `app/m1/ml_contract.py` | New `MODEL_VERSION`, `ARCHITECTURE_VERSION`, `PARAMETER_COUNT`, `CHECKPOINT_SHA256`, `SPEC_SHA256`. |
| Loader | `app/m1/frozen_model.py` | Load the new class and check the new specification. Its `separate_recording` keeps two outputs (heart, lung); the third output (rest) is not stored. Update `provenance()`: band-limited outputs, three-output mixture rule, training data. |
| Worker | `app/m1/worker.py` | No change expected; it already writes `heart` and `lung`. |
| Deployment | `deploy/compose.ml.yaml`, `deploy/ML_WORKER_RUNBOOK.md` | New model folder and paths. Copy `endpoint.pt` and the specification to the runtime `models` folder. The worker still runs on the server processor; the GPU is used only for training. |
| Old results | none | Jobs are unique per recording and model version, so old results keep the old version name. Check in the browser that an old recording can be separated again with the new model. |
| Analysis | `app/m1/analysis_engine.py` | Re-check the murmur, crackle and wheeze findings on the new outputs. The new heart output stops at 250 Hz and murmurs can reach higher. If the findings get worse, run the heart analysis on the original recording only. |
| Listening sample | `frontend/public/audio/listening-sample/` | Generate the heart and lung tracks again with the new model and update `provenance.json`. Same HLS-CMDS sample, so no new publication permission is needed. |
| Page text | `frontend/src/studio/SoundDesk.tsx`, `messages-ar.ts` | "Heart and lung tracks are outputs of the current StethoFuse model" stays true after the sample is regenerated. Check both languages. |
| Tests | `tests/test_m1_analysis_worker.py` and model tests | New contract values; a test that the loader refuses a changed file; a test that the three outputs add up to the input. |
| Measurements | none | Repeat the processing time (Section 6.3.4) and the end-to-end test (Section 6.3.2) with the new model. |

Deploy only when the owner asks, with the checks in `OwnerRelease/DEPLOYMENT.md`.

Outcome B needs no application change.

## Report

### Change now, before the questionnaire is sent

- Table 3.3 and Appendix F, Q12: the question says the model was trained on a manikin. Change
  it when the result is known, before the emails go out on 28 December 2026.

### Outcome A

| Section | Change |
|---|---|
| Abstract | Training data, final-test result against the plain filter, PENN and the old model. |
| 1.4 Project Scope | "trained and tested with public datasets of patient recordings". |
| 1.5 Project Limitations | Replace the manikin limitation with the new one, for example no recordings from the project's own device. |
| 2.5 Datasets | Name the datasets used and add their citations to the references. |
| 2.7.1, Table 2.1 | Add the separation tools that were compared, for example PENN and NeoSSNet. |
| 3.2.3, Table 3.3 and Appendix F (Q12) | Training data wording. |
| 4.2, Figure 4.1 | "public datasets" instead of "public paired dataset". |
| 4.5, Figure 4.4 | Class name of the new model. |
| 4.5.2, Table 4.17 | Compared methods and the selected version. |
| 4.5.3 | Band-limited targets (heart below 250 Hz, lung 60 to 1,200 Hz), three outputs that add up to the input, parameter count, training data. |
| 4.5.3.5 | New model identity. |
| 5.2.2, 5.2.3 | PyTorch with ROCm on the AMD GPU for training; the application still runs on a processor. |
| 5.5.3 | Model description in the separation process. |
| 5.9.1, Table 5.8 | New issue: the manikin model did not work on patient recordings; solved by training with patient recordings. Slow processor training; solved with the GPU. |
| 6.1, Table 6.1, Appendix E | New test count. |
| 6.3.2, Table 6.6 | Repeat ST03 timing with the new model. |
| 6.3.3, Tables 6.7 and 6.8 | Rewrite: final-test datasets, methods, results per source and per loudness level, manikin check. |
| 6.3.4, Table 6.9 | New processing times. |
| 7.2, 7.3 (Table 7.1), 7.4, 7.5 | New numbers, contribution, limitations and future work. |
| Appendix E settings table, Appendix H last paragraph | New dataset and model details. |
| List of Abbreviations | Add new abbreviations, for example ROCm and ICBHI. |

### Outcome B

The live model stays, so the design and implementation chapters stay. The patient-recording
test is still a real result and goes into the report:

| Section | Change |
|---|---|
| Abstract | One sentence: on patient recordings the model was not better than a plain filter. |
| 1.5, 7.4 | The manikin limitation now has a measured result on patient recordings. |
| 6.3.3 | New part: the test on patient recordings, with the plain filter, PENN and the live model. |
| 7.5 | Future work: better training data or a different method for patient recordings. |
| Table 3.3 and Appendix F (Q12) | Keep the manikin wording, because it stays true. |
