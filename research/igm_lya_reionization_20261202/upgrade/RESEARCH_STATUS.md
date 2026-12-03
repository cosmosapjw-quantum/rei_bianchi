# Research status on 3 December 2026

The upstream physical solver used for this comparison is REI 50fa4aeeb506692ce072573abf54fd3b28141fc1. The two backgrounds tested in the high-resolution comparison have zero shear and positive shear with s/H_FLRW=0.01 at mean redshift 20. The source perturbations are an ionizing escape fraction of 0.25 in place of 0.20 and a starting gas temperature of 20 K in place of 8.10 K.

| Original dependency | What the new calculations establish | Remaining scope |
|---|---|---|
| AX10, ray observables | Conditional red-wing direct transmission, a finite line profile, path-length sensitivity and an independent coherent-wing scattering control | Aperture-resolved transfer through the evolving patchy gas of the z=7 direct-beam experiment remains open. |
| AX11, response convergence | Photoionization-threshold-resolved remapping removes the matched-a and matched-t failures on the tested spectral ladders. The independent IMEX time ladder resolves every active signed-shear coordinate on both clocks. | These are empirical componentwise tests for the stated cases, resolutions and floors. Additional shear families, angular and spatial discretizations and atomic uncertainties require their own controls. |
| AX12, variant tests | At both joint refinements, every active direct and signed-shear response passes for the stronger source and warmer initial condition. The stronger-source/shear interaction also passes. | Every warmer-initial-condition/shear double difference lies below its field-specific floor. Relative convergence of that interaction is unmeasurable in this test. |
| AX13, scientific figures | Archived five-case H/He histories, ionizing-source and initial-temperature differences, direct and scattered light, thermal budget and resolution tests have vector figures and accompanying numerical records. | The five-case figure and refined two-background solver comparison use different declared grids. |
| AX14–AX16, upstream tasks | This branch supplies inputs and diagnostic products. | No full acceptance of these nodes is claimed. |

The source DAG recorded 10 accepted nodes of 17 before this experiment. The present branch supplies scoped evidence to the owner. It does not recalculate that historical count.

The principal separations of numerical and physical effects are obtained by common-input comparisons. With band boundaries resolved, changing the time integrator has a small measured effect. With the ray path and expansion fixed, exchanging neutral and thermal histories identifies the direct broadening contribution. Re-evolving the coupled gas with the hydrogen continuum cooling replacement measures its feedback. A fixed skewer with a rotated velocity gradient isolates the prescribed geometric response on the particle–mesh realization. These tests answer different questions and have separate error measures.
