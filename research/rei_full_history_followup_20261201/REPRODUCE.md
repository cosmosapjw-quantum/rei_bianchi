# Reproduction

On the original workstation, with the immutable source and previous research directories available, inspect BASELINE.json, BUILD.json and EXECUTION_*.json. The scripts use absolute pinned local paths. Run the following in a new output directory/worktree copy of this research directory, avoiding overwrite of existing runs and build paths:
1. python full_build.py (fresh isolated donor build)
2. python photon_counting.py
3. python run_full.py initial
4. python run_full.py refine
5. python run_geometry.py
6. python verify_full.py
7. python geometry_audit.py

The exact argv and SHA for every lane are in its RECEIPT.json. Nodal resource caps are part of the recorded experiment; elapsed times and partial endpoints need not reproduce bitwise. Compare physical outputs and hashes according to the numerical vs byte identity required. The prior source archive and upstream caches remain external dependencies; the new archive is an increment, not a standalone full source archive.
