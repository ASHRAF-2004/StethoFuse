# Third-party notices

This is an attribution index, not a replacement for upstream licenses. No project-wide license is granted by this file.

| Material | Source and terms |
| --- | --- |
| React, React Router, Vite, TypeScript, TanStack Query, Anime.js, Firebase SDK | Versions are recorded in `frontend/package-lock.json`; retain each package's included license when redistributing. |
| FastAPI, Starlette, Pydantic, PyTorch and Python dependencies | Runtime/worker versions are recorded in `deploy/requirements-*.lock.txt`; research dependencies have separate requirements. Consult each upstream license. |
| Phosphor icons | `@phosphor-icons/react`; upstream MIT license. Brand marks are not replaced with approximate interface icons. |
| Chillax | Indian Type Foundry / Fontshare. [Font and license source](frontend/public/assets/fonts/studio/Chillax-LICENSE-SOURCE.txt); unchanged webfont sources are in `FONT-SOURCES.json`. |
| IBM Plex Sans Arabic | SIL Open Font License 1.1; [included license](frontend/public/assets/fonts/studio/IBM-OFL.txt). |
| Historical self-hosted fonts | Cormorant Garamond, Lora, Manrope and Source Sans 3 license notices remain beside their files in `frontend/public/assets/fonts/`. They do not define the current UI typography. |
| Google sign-in mark | Google's unmodified official asset; [source and branding guidance](frontend/public/brand/GOOGLE_SOURCE.md). Google retains its trademark rights. |
| PENN separation model | Wang, Yang, Gao and colleagues, IEEE Journal of Biomedical and Health Informatics, 2026. [Source](https://github.com/HsiWu/PENN-for-chest-sound-separation). The source repository declares no licence. Its code and weights are not redistributed here; the server keeps them and the worker checks their hashes. StethoFuse is not affiliated with the authors. |
| Murmur network training data | [CirCor DigiScope 1.0.3](https://physionet.org/content/circor-heart-sound/1.0.3/) and [PhysioNet/CinC Challenge 2016](https://physionet.org/content/challenge-2016/1.0.0/), both Open Data Commons Attribution 1.0, and [ICBHI 2017](https://bhichallenge.med.auth.gr/) lung recordings under its research-use terms. No recordings or weights are in this repository. |
| Research datasets and model implementations | Dataset access is not granted by this repository. Follow each dataset's and model source's terms and citations. Weights and private recordings are excluded from Git. |
| Public audio demonstration | [Sample attribution](frontend/public/audio/listening-sample/ATTRIBUTION.md) and [machine-readable provenance](frontend/public/audio/listening-sample/provenance.json). This is a research example, not patient or diagnostic evidence. |

The StethoFuse identity and approved owl artwork remain project assets. Do not infer redistribution rights from their presence in a public repository. README design references inspired documentation structure only; their source code, logos and screenshots are not incorporated.
