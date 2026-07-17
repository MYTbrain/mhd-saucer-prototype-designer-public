# Rough Build-Cost Model

The build-cost model is a rough-order-of-magnitude comparison layer. It is not a procurement quote, supplier estimate, or build authorization. It does not modify the MHD force, power, hover, mass-closure, or measurement equations.

All assumptions are user-editable in `presets/cost_assumptions.yaml`. The model combines coarse proxies for structure and fabrication, field-system hardware, power electronics, electrodes/current drive, plasma or seed systems, instrumentation, thermal or cryogenic support, tether/external supply hardware, and contingency.

## Intended Use

- Compare candidate architectures on a consistent ballpark basis.
- Identify designs whose apparent physics performance depends on unusually expensive field, power, or thermal systems.
- Rank candidates by estimated build cost, cost per lift equivalent, or lift per $1,000.

Do not use these values as purchase orders or supplier commitments. Actual costs vary heavily with supplier, specification, quantity, custom fabrication, safety review, test-facility requirements, and availability of used or surplus equipment.

## Important Caveats

- Copper and rare-earth/magnet prices are volatile.
- REBCO/HTS tape and cryogenic-system costs vary sharply with specification and procurement scale.
- Capacitors, switching, protection, and other pulsed-power hardware are highly application-specific.
- Tethered mode excludes external supply mass from hover closure, but the cost model includes a separate external supply and cabling allowance.
- Ideal/manual technology presets use placeholder costs, receive low confidence, and carry `IDEALIZED_COST`.

The low/high range is an uncertainty band derived from the selected cost mode. It is deliberately broad.

## Cost-Normalized Ranking

The blended lift/power/cost objective combines normalized lift per kW (60%) and lift per $1,000 (40%), then reduces the score for infeasible, idealized, or heavily flagged candidates.

The balanced first-build score uses normalized displayed-candidate values with these weights: lift 18%, lift per kW 18%, lower power 14%, lower cost 16%, smaller diameter 10%, lower tethered hover gap 14%, and lift per $1,000 10%. The same build-risk penalty is then applied. These scores are comparison aids, not feasibility evidence.
