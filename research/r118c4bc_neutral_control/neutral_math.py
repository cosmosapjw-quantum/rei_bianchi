def score(xfull,xhalf):
    return abs(xfull-xhalf)/max(1-xhalf,1e-8)
def phase(r1,r1_aligned,r2):
    return r1_aligned-r1,r2-r1_aligned
