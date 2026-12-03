"""Check the analytic first variation of the directional direct beam.

Run with the directory containing the archived receiver.py on PYTHONPATH.
The gas histories, clocks and emission photon profile are held fixed while
the Bianchi shear primitive is scaled about zero, as in profiles.py.
"""
from pathlib import Path
import json

import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.special import wofz

from receiver import AE, AREA, C, GAMMA, KB, MH, MPC, NU, history, quadrature, ray, sample


def compare():
    gas = history(0.01)
    scale, times, shear, n_h, x_hi, temperature = gas
    t_em = np.interp(AE, scale, times)
    path = (times - t_em)*C/MPC
    b_em = np.interp(0., path, shear)
    edges = np.r_[1., path[(path > 1.) & (path < 10.)], 10.]
    distance, ray_weights = quadrature(edges, 8)
    a, b, density, neutral, temp = sample(scale, path, [shear, n_h, x_hi, temperature], distance)

    spectral_nodes, spectral_weights = leggauss(96)
    red_offset = 500.*(spectral_nodes + 1.)
    nu0 = (AE/a[:, None])*NU*(1. - red_offset*1e5/C)
    width = (NU/C*np.sqrt(KB*temp/MH))[:, None]
    z = (NU - nu0 + 1j*GAMMA/(4.*np.pi))/(np.sqrt(2.)*width)
    complex_profile = wofz(z)
    profile = complex_profile.real / (np.sqrt(2.*np.pi)*width)
    w_prime = -2.*z*complex_profile + 2j/np.sqrt(np.pi)
    # Positive-red detuning is nu_alpha - nu, hence d/dnu = -d/ddetuning.
    profile_derivative = -w_prime.real/(2.*np.sqrt(np.pi)*width**2)
    column_weights = ray_weights*MPC*density*neutral
    direct = np.exp(-AREA*np.einsum("i,ij->j", column_weights, profile))
    tangent = 3.*direct*AREA*np.einsum(
        "i,ij->j", column_weights, nu0*profile_derivative*(b-b_em)[:, None]
    )

    def difference(factor):
        rescaled = (scale, times, factor*shear, n_h, x_hi, temperature)
        return (np.exp(-ray(.01, 1., red_offset, order=8, history_data=rescaled)) -
                np.exp(-ray(.01, 0., red_offset, order=8, history_data=rescaled)))

    epsilon = .001
    numerical = (difference(epsilon)-difference(-epsilon))/(2.*epsilon)
    peak_error = float(np.max(np.abs(tangent-numerical)))
    assert peak_error < 1e-10
    by_center = []
    for centre in (100., 200., 400.):
        weights = spectral_weights*np.exp(-.5*((red_offset-centre)/80.)**2)
        by_center.append({
            "centre_km_s": centre,
            "analytic_pp": float(100.*np.average(tangent, weights=weights)),
            "finite_difference_pp": float(100.*np.average(numerical, weights=weights)),
        })
    return {
        "max_abs_spectrum_difference_fraction": peak_error,
        "path_proper_Mpc": [1., 10.],
        "emission_z": 7,
        "source_red_window_km_s": [0., 1000.],
        "emission_nodes": 96,
        "line_width_km_s": 80.,
        "relative_shear_step": epsilon,
        "line_integrals": by_center,
    }


if __name__ == "__main__":
    output = Path(__file__).with_name("voigt_tangent.json")
    output.write_text(json.dumps(compare(), indent=2) + "\n")
