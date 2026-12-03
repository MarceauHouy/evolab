#!/usr/bin/env bash
# Builds the release binary and .deb/.rpm bundles inside the build container.
set -euo pipefail
cd /src/app
export CARGO_HOME=/src/.cache/cargo CARGO_TARGET_DIR=/src/.cache/target npm_config_cache=/src/.cache/npm
[ -d node_modules ] || npm ci
[ -f public/pyodide/pyodide.mjs ] || npm run setup
npx tauri build --bundles deb,rpm
ls -l /src/.cache/target/release/bundle/*/
