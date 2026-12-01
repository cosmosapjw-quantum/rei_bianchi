from neutral_math import score,phase
assert abs(score(.99999,.99998)-.5)<1e-10
assert abs(sum(phase(2.,3.,4.))-(4.-2.))<1e-14
print('neutral metric and phase decomposition passed')
