## What this changes

## Why

## Checks

- [ ] `pytest` passes in `engine/` (and new behaviour has a test against an analytical or exact result where one exists)
- [ ] `npm run typecheck && npm test` pass in `app/`
- [ ] If a model's metadata changed: `python engine/tools/make_model_docs.py docs/MODELS.md` was re-run
- [ ] If a model's results change for the same parameters and seed: its version is bumped and the CHANGELOG says so
- [ ] References are given for any new equation or theoretical prediction
