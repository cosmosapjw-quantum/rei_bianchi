# Observed failures

R1 orchestration before any git mutation: pathlib Path has no endswith; corrected x.name.endswith. Scientific artifacts unchanged.

R1 environment: repository uses sparse checkout; initial git add refused newly scoped files. Used explicit git add --sparse for the authorized scope; sparse checkout configuration unchanged.
