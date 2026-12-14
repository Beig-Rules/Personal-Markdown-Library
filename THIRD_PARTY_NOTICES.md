# Third-party notices

Personal Markdown Library bundles the third-party components below.
Their licences apply to those components, not to this application's own
code. This file ships in the source archive, the Windows one-folder /
single-file builds and the installer.

## Python runtime

| Component | Version | Licence |
|---|---|---|
| FastAPI | 0.168.0 | MIT |
| Starlette (transitive) | — | BSD-3-Clause |
| Uvicorn | 0.56.0 | BSD-3-Clause |
| watchdog | 7.1.1 | Apache-2.0 |
| PyYAML | 6.0.4 | MIT |
| python-multipart | 0.0.34 | Apache-2.0 |
| Pydantic (transitive) | — | MIT |

## Optional tray extra (Windows build)

| Component | Version | Licence |
|---|---|---|
| pystray | 0.19.5 | LGPL-3.0 — used as an unmodified library; its source is available from the pystray project (PyPI: `pystray`). The tray is optional: the app runs identically without it. |
| Pillow | 11.0.0 | HPND (permissive) |

## Build tooling (not part of the application's licence)

| Component | Version | Licence |
|---|---|---|
| PyInstaller | 6.11.1 | GPL-2.0-or-later **with the PyInstaller bootloader exception**, which explicitly permits distributing applications built with it under any licence. |
| Inno Setup | 6.x | Inno Setup licence (free for commercial use) |
| Vite / Vitest / TypeScript (dev only) | 6.4.6 / 2.1.9 / 5.9.3 | MIT / MIT / Apache-2.0 |

## Frontend (bundled into `frontend/dist`)

| Component | Version | Licence |
|---|---|---|
| React, React DOM | 18.3.1 | MIT — Copyright (c) Meta Platforms, Inc. and affiliates |
| CodeMirror, @codemirror/lang-markdown, @codemirror/language-data | 6.0.2 / 6.5.3 / 6.5.2 | MIT — Copyright (c) Marijn Haverbeke and contributors |
| Vazirmatn font (@fontsource/vazirmatn) | 5.3.1 | SIL Open Font License 1.1 — Copyright 2015 The Vazirmatn Project Authors (https://github.com/rastikerdar/vazirmatn). The font is bundled unmodified; the full OFL-1.1 text is at https://openfontlicense.org and in the `@fontsource/vazirmatn` package `LICENSE` file. |

MIT/BSD/Apache components: the copyright notice and licence text of
each component are retained in its distributed package; the standard
texts are at https://opensource.org/licenses/MIT,
https://opensource.org/licenses/BSD-3-Clause and
https://www.apache.org/licenses/LICENSE-2.0.

## This application's own licence

Not yet decided by the owner (launch gate §11: repository visibility
and licence are confirmed before upload; default is private). Until a
`LICENSE` file is added, no rights to this application's own code are
granted beyond private use by the owner.
