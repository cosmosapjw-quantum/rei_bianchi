import math
def energy_residual(r,f):
    terms=[13.598434599702*r[0],f*24.587389011*r[1],f*(24.587389011+54.41776)*r[2],r[3]]
    return math.fsum(terms),math.fsum(map(abs,terms))
def budget(total,dt,span):
    assert total>=0 and 0<=dt<=span and span>0
    return total*dt/span
