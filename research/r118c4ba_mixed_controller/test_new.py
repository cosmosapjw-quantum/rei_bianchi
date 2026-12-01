from mixed_math import score
assert abs(score(1e-7,2e-5,1e-6,1e-4)-.2)<1e-15
assert score(2e-6,0.,1e-6,1e-4)>1.
assert score(0.,1e-5,1e-6,1e-4)<1.
print('mixed component error control passed')
