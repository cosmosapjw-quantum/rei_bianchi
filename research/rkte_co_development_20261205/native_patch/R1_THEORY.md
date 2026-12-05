# REI.R1 numerical and receiver analysis

## R1 · Original AX and REI.R1 scope

Read the Dec 5 coordinated native PLAN-NEXT, dossier XV and node REI.R1 at 970342f24e806ceb277f1ef358af041519f350f8. The publication tree is 0fbf72b0accc513b4863496e03662475c4302678 and its native solver is 50fa4aeeb506692ce072573abf54fd3b28141fc1. Their native crate sources equal the planning branch. Git hashes bind source, not numerical success. Target native threshold and Compton integration; AX remains at 10 of 17 accepted. Additional independent question: what receiver errors can remain when a positive spectral remap conserves number and energy?

## R2 · Map the donor terms to native energy per H

The native unknowns are three species fractions and gas energy in eV per H. The provider's Compton exchange is erg cm^-3 s^-1. Divide by proper H density for the AB history, multiply by dt/ev_erg for an energy increment. Geometry enters through the native directional optical slabs and proper interval. The VigilODE 27840896398b03efe64ba6f3da196741b3421047 contribution is pivoted LU and normalized residual in rei_vigilode.patch. The newer VigilODE frontend Auto methodology motivates an optional defect-based split/full policy. SymBoltz (arXiv:2509.24740, §2.2) motivates keeping the supplied equations; its FLRW optical history is a separate model.
