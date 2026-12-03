# Third-party components

EvoLab bundles or depends on the following components. Their licences apply to them, not the
EvoLab MIT licence. The desktop bundle and the offline web build include the Pyodide runtime and the
Python wheels listed below, unmodified, as downloaded from the Pyodide distribution with their
SHA-256 checksums verified (`app/scripts/fetch-pyodide.mjs`).

| Component | Version | Licence | Use |
|---|---|---|---|
| Pyodide (incl. CPython compiled to WebAssembly) | 314.0.8 | MPL-2.0 (Pyodide); PSF-2.0 (CPython) | Python runtime inside the application |
| NumPy | 2.4.6 | BSD-3-Clause (bundled libraries: see NumPy's LICENSES_bundled.txt) | numerical engine |
| SciPy | 1.18.0 | BSD-3-Clause (bundled libraries: see SciPy's LICENSES_bundled.txt) | statistics, special functions |
| Pydantic / pydantic-core | 2.12.5 / 2.41.5 | MIT | parameter and protocol validation |
| typing-extensions, annotated-types, typing-inspection | — | PSF-2.0, MIT, MIT | Pydantic dependencies |
| React, React DOM | 19 | MIT | user interface |
| Plotly.js (plotly.js-dist-min) | 4 | MIT | scientific plots |
| Tauri, tauri-plugin-dialog, tauri-plugin-fs | 2 | MIT or Apache-2.0 | desktop shell |
| Vite, TypeScript, Vitest | — | MIT, Apache-2.0, MIT | build and test tools (not shipped) |
| pytest | — | MIT | engine tests (not shipped) |

The full licence texts are distributed with each package (`node_modules/*/LICENSE`, the
`*.dist-info/` directories inside each wheel, and the Rust crates' `LICENSE*` files). Run
`npx license-checker --summary` in `app/` or `cargo license` in `app/src-tauri/` for an exhaustive
list of transitive dependencies.
