# AGENTS.md

## Project purpose

This repository is a standalone prototype MHD saucer design tool for 0.3-4.0 m test articles. It is not a full-scale vehicle design package and it is not dependent on the separate MHD evidence/corpus repository.

Primary objective: help identify what first MHD model saucer to build by evaluating measurable B-reversible MHD force, pressure density, tethered hover, burst untethered hover, sustained untethered hover, mass burden, power burden, and build feasibility.

## Non-negotiable physics constraints

- Do not redesign the physics model unless explicitly asked.
- Hover-closure pressure uses exactly one angular factor: `Δp = eta_nonangular J B δ sin(theta)`, where `eta_nonangular` excludes orientation. Aggregate compatibility mode instead uses `eta_total = sin(theta) * eta_nonangular` and omits the separate sine term.
- Core ohmic power relation: `P_ohmic = A δ J^2 / σ`.
- Required-pressure relation: `Δp_req = F_req / A_active`.
- Tethered mode excludes external power-supply mass, but includes tether loss, supported tether mass, and measurement-contamination flags.
- Untethered mode includes onboard energy/power mass in the mass-power closure loop.
- The primary confirmatory diagnostic is the randomized complete-block four-state interaction `F_BI = [F(+B,+I)-F(-B,+I)-F(+B,-I)+F(-B,-I)]/4`; fixed-current B-odd is secondary.
- 10 m cases are scaling references only. The critical design range is 0.3-4.0 m diameter.
- Ideal/manual presets must remain clearly marked as idealized assumptions, not real engineering claims.
- Do not add evidence-pack/corpus integration unless explicitly asked. The app must run standalone using built-in presets.

## Repository layout

- `mhd_saucer/`: pure Python physics, mass, measurement, hover, tether, solver, and optimizer modules.
- `presets/`: YAML presets for prototype scales, test goals, power architectures, pressure targets, plasma methods, magnetic systems, current drives, and measurement setups.
- `docs/`: product, equation, optimization, power, hover-tier, scaling, validation, and assumption specifications.
- `app/streamlit_app.py`: first-pass Streamlit interface.
- `tests/`: validation anchors and regression tests.
- `examples/`: scenario YAML examples.

## Setup and validation commands

Use the smallest reproducible workflow:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -e .[dev]
pytest
streamlit run app/streamlit_app.py
```

If the environment already exists, reuse it. Do not reinstall dependencies unnecessarily.

## Engineering rules

- First make tests pass; then boot the app.
- Keep changes small, local, and reviewable.
- Prefer adding tests for behavior changes.
- Do not broadly refactor during stabilization tasks.
- Do not introduce production dependencies without a clear reason.
- Do not remove validation anchors to make tests pass.
- Do not hide failed physics assumptions by weakening warnings or feasibility flags.
- Keep units explicit in function names, variables, docstrings, and UI labels.
- Avoid silent unit conversions unless they are documented.

## Done means

A task is complete only when:

1. Relevant tests pass.
2. The Streamlit app starts when the task touches UI or presets.
3. The final response lists tests run and their status.
4. The final response lists files changed.
5. Remaining blockers are stated explicitly.

## Subagent policy

Use subagents only when they reduce risk or runtime for a bounded parallel review. Do not spawn subagents for small single-file changes.

Good subagent uses:

- one testing/runtime reviewer to inspect setup, imports, packaging, and app boot;
- one physics/product reviewer to confirm changes did not break the MHD, hover-tier, tether, or scaling assumptions;
- one UI reviewer after the app is already passing tests.

Bad subagent uses:

- broad redesign;
- speculative new features;
- duplicating the same implementation work in multiple branches;
- evidence-pack integration before it is requested.
