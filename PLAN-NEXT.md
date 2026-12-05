# Next development entry — 5 December 2026

Start from [the RKTE co-development plan](docs/plans/2026-12-05-rkte-co-development.md). REI.R1 reproduces and integrates the published threshold/IMEX path independently of REC and BASS. REI.R2 binds the existing gas/history APIs to the shared typed schema; REI.R3 joins an actual matching REC initial slice only after both adapters are ready. Spectral feedback, BASS optical consumers and advanced response work have separate readiness conditions. The baseline conditional AX goal does not wait for full CMB or a full adjoint.

Scientific authority: `0fbf72b0accc513b4863496e03662475c4302678` and `research/igm_lya_reionization_20261202/upgrade/RESEARCH_STATUS.md`. Original acceptance is unchanged: 10/17, new admission delta 0. Prior next-step records remain below as historical evidence.

## Native numerical execution for current and subsequent nodes

Final physical evolution, interpolation, quadrature, reductions, refinement scoring and acceptance predicates run in the Rust release path. Python handles argument and data-file preparation, native process dispatch, parsing, rendering and serialization. Each subsequent REI node and handoff follows the same rule. Retain original native operators and thresholds while choosing numerical solvers by measurable error, stability and work. Use contiguous numerical buffers and independent bounded parallel tasks when justified. Keep a scalar reference, deterministic reductions, hardware-dispatched SIMD plus a portable fallback, and measured runtime/memory evidence for every claimed acceleration.

REI.R1 is complete at the scoped comparison described in `research/rkte_co_development_20261205/native_patch/NODE_RESULT.json`. Its final seven-field two-clock results are in `native_patch/rust_score/RESULTS.json` relative to that research directory. The Rust scorer, exact tests and benchmark are described in the sibling native patch README. Advance the original AX admission only on its own evidence.
