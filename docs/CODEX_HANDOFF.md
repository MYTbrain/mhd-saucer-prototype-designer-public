# Codex Handoff

Use this exact first prompt in Codex:

```text
You are working in the uploaded `mhd-saucer-prototype-designer` repository.

This is a prototype MHD saucer design tool for 0.3-4.0 m test articles.

The optimistic goal is untethered hover, but the tool must explicitly evaluate:
1. measurable B-reversible MHD force,
2. pressure-density demonstration,
3. tethered hover,
4. burst untethered hover,
5. sustained untethered hover.

Do not redesign the physics model. First, install dependencies and run the tests.

Fix only packaging, import, typing, or simple implementation errors needed to make the existing tests pass. After tests pass, verify that `streamlit run app/streamlit_app.py` starts. Do not add new features yet. Do not broadly refactor.

Report:
1. tests passed/failed,
2. files changed,
3. app start status,
4. remaining blockers.
```

## Important instructions

- The critical size range is 0.3-4.0 m diameter.
- 10 m cases are scaling references only.
- Tethered mode excludes external power supply mass but includes tether loss and supported tether mass.
- Untethered mode includes onboard energy/power mass in the mass-power closure loop.
- Randomized complete four-state B/I blocks and the F_BI interaction contrast are primary; fixed-current B-reversal is secondary.
- Do not turn ideal/manual presets into real engineering claims.
