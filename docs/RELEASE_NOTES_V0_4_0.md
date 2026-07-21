# Version 0.4.0 - Research-Bounded Inference Audit

## Outcome

Version 0.4 moves the recovered research from a source-display layer into a
source-to-assumption audit. The application can now answer: which record is
being used as an analog, whether the quantity and unit match, whether the
current value falls inside that record, which operating state was tested, and
which package/closure fields are still missing.

It does not automatically replace legacy preset values. The research manifest
still prohibits solver-value promotion, the accepted package remains the sole
scientific authority, and credited MHD force remains 0 N.

## Product changes

- Added a Research Atlas **Model Translation** tab with:
  - preset-by-model-quantity evidence-proximity heatmap;
  - current nominal preset versus reported-bound table;
  - operating-state, duty, source, failure, and package details;
  - reduced-model limitation register;
  - downloadable translation inventory and default audit.
- Changed timeline and decade-matrix coverage to default to all 2,357 linked
  ingredient assignments across 1,592 distinct resources, with non-additive
  labeling and an explicit primary-assignment-only comparison mode.
- Added candidate-specific parameter audits to the Candidates workflow and
  research-context JSON sidecar.
- Added explicit sensitivity-only reason codes, unresolved force-transfer
  factors, and the complete operating-state compatibility field list.
- Added research-derived risk labels to plasma, magnet, current, power, and
  measurement presets without changing their numerical authority.
- Added the accepted provisional 20 Pa diagnostic target and goal as explicit
  selectable presets.
- Added cross-tool custody status so missing historical Hover Closure, DPM,
  Repository Analyzer, and Wolfram artifacts cannot be mistaken for runtime
  evidence.

## Accuracy fixes

- Fixed cross-method sampling so a method cannot inherit the current method's
  B, conductivity, thickness, or coupling range.
- Fixed candidate-budget truncation so later method contexts are not silently
  dropped and reported context counts match represented contexts.
- Passed the selected optimization target into the small grid search and
  applied exact final ordering by that UI metric.
- Applied hover-required test-goal mode and power architecture on goal change,
  while preserving later user overrides.
- Added explicit onboard buffer mass to hybrid tethered solver and dashboard
  mass accounting.
- Kept candidate research audits attached to each candidate's own current-path,
  source-density cap, energy, power, and force-noise inputs instead of replacing
  them with live sidebar values.
- Counted a requested target above a reported comparator as an explicit
  research-bound overreach so the candidate warning cannot disappear.
- Clarified that the complete-system planner is a fresh fixed-preset sweep, not
  a replay of a recovered historical sealed study and not driven by live
  sidebar values.
- Packaged all runtime preset YAML files in the installable distribution and
  verified that they load from an isolated wheel installation.
- Expanded recipe exports to retain the selected candidate's material mass,
  hybrid buffer, power, current, measurement, tether, and safety-limit inputs.
- Preserved byte-pinned registry, DPM schema, and research payload identities
  with Git attributes; standalone tests verify bundled pins while the complete
  MHD/DPM/B-002 custody test skips only when its external repositories are
  absent.

## Guardrails retained

- model/schema/policy 3.0.0 accepted state;
- `production_outcome=real_diagnostic_data_required`;
- `physical_build_state=locked_not_authorized`;
- accepted registry as sole runtime scientific authority;
- EAD as the credited force baseline;
- credited MHD force of 0 N until whole-device reversible force and neutral
  momentum closure;
- randomized complete four-state `F_BI` as the primary diagnostic estimator;
- 0.3-4.0 m principal search and separate 10 m scaling-reference lane;
- no project-impact-score use as parameter confidence, journal impact factor,
  or solver weight.
