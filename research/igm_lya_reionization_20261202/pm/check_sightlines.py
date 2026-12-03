"""Recompute the archived spatial transmissions from the RKTE field checkpoint."""
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from receiver import emission, rates, skewers

def main():
    density, neutral, temperature = emission(.01)
    h, s = rates(1/8, .01)
    cases = (("uniform", "uniform", True), ("uniform_no_pec","uniform",False),
             ("inside_out","inside-out",True))
    with np.load(ROOT/"skewers.npz") as archived, np.load(ROOT/"pm/z7_fields.npz") as grid:
        for key, mode, velocities in cases:
            calculated, origins = skewers(grid, archived["v_kms"], neutral, density, temperature,
                                          h+2*s, velocities=velocities, mode=mode)
            np.testing.assert_array_equal(origins, archived["origin_xyz"])
            np.testing.assert_allclose(calculated, archived[key], atol=5e-14, rtol=0)
            print(key, calculated.size, "transmissions. Maximum absolute change",
                  float(np.max(np.abs(calculated-archived[key]))))

if __name__ == "__main__":
    main()
