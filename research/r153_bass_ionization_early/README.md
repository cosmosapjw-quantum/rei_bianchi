# R153-REI-BASS-IONIZATION-EARLY

Baseline REI `974d430623` (R118-C4AS C10). Companion of REC
`research/r153_early_saha_history` and BASS
`research/r153_cloud_regular_massive_sky`.

## Purpose

BASS R153 histories start at z_i = 1e4 to 1e5. Their electron history is the REC
early table (Saha above z = 8000, HyRec below) joined to the native REI segment
(AX08 mean redshifts 20..4) and the z < 4 continuation by
`rust/rei_microphysics/examples/bass_ionization.rs` (R110). That merge already
takes `--z-emit`; this round verifies it for an emission redshift in the fully
ionized plasma and makes the helium convention of the two owners explicit.

## What changed

* `src/bass_ionization.rs`: `rec_plateau(&[Knot]) -> f64`, the largest x_e of a
  recombination table (1 + 2 f_He of the recombination owner when the table starts
  fully ionized), and the unit test
  `early_emission_table_keeps_its_knots_and_reports_the_helium_mismatch`.
* `examples/bass_ionization.rs`: option `--f-he F` (helium fraction used for the
  ceiling 1 + 2 f_He of the z < 4 continuation and for the electron domain of
  `--physical-tail`; default unchanged, the AX08 value) and two report keys,
  `rec_max_xe` and `rec_max_minus_full`.

Nothing else is touched. The merged table written with default options is byte
identical to the one written by the pre-R153 binary (checked on the z_emit = 1e5
table below).

## Measured (this cloud session)

Input: REC `rec_early_history --z-emit 100000` (8507 knots) and AX08 case `ZERO`.

| Quantity | Default (`f_He` = AX08) | `--f-he 0.0818841622342170172` (REC) |
|---|---|---|
| knots: REC / REI / continuation | 8486 / 1001 / 400 | same |
| REC minus REI x_e at z = 20 | 1.0349e-5 | same |
| `rec_max_xe` | 1.16376832446843248 | same |
| `rec_max_minus_full` | 1.1656e-3 | -1.6e-15 |
| x_e at z = 0 | 1.16260270341903005 | 1.16376832446843403 |

The two owners use different helium number fractions: REC
0.2454/((1 - 0.2454) 3.97153) = 0.0818841622, the AX08 cases
0.2454/(4 (1 - 0.2454)) = 0.0813013517. With the default the table drops by
1.17e-3 between its Saha plateau and its z = 0 end; `--f-he` removes that at the
ends. The REI segment itself (z = 20..4) still carries the AX08 abundance: a 0.05 %
inconsistency of x_e in the singly ionized helium plateau that only a rerun of the
REI cases with the REC composition would remove.

`merge_with_physical_tail` rejects an early REC table unless it is given the REC
helium fraction, because it enforces 0 <= x_e <= 1 + 2 f_He on every owner.

`cargo test --release --locked --lib --tests`: 358 passed, 0 failed (73 test binaries; 1 new unit test).

## Scope

No new physics. The z < 4 continuation remains the R110 conditional placeholder.
