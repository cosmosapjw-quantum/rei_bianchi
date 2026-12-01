from controller import factor,accept
assert accept(.1,.1) and not accept(.11,.1)
assert factor(0.,1e-5,2)==2 and factor(1.,1e-5,2)==.25
assert .8<factor(1e-5,1e-5,2)<.9
print('controller policy regression passed')
