"""Compare screens supplied by independently evolved 8192/16384 gas histories."""
import json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
base=np.genfromtxt(D/'screens/ref64.csv',delimiter=',',names=True)
fine=np.genfromtxt(D/'fine_history_screen.csv',delimiter=',',names=True)
assert np.array_equal(fine["a"],base["a"]) and len(base)==65
assert np.max(np.abs(fine["t"]-base["t"])/np.maximum(np.abs(base["t"]),1.)) < 1e-12
names=["tau","I0","I2","I4","Qspin2","tangentI2","tangentQspin2"]
z={k:{"max_abs":float(max(abs(fine[k]-base[k]))),"end_delta":float(fine[k][-1]-base[k][-1])} for k in names}
(D/'HISTORY_SCREEN.json').write_text(json.dumps(z,indent=2)+'\n')
print(json.dumps(z))
