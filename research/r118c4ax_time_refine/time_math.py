import math
def refine(values):
    v=list(map(float,values));assert len(v)>=3 and all(math.isfinite(x) for x in v)
    dif=[a-b for a,b in zip(v[:-1],v[1:])]
    return dict(values=v,differences=dif,orders=[math.log2(abs(a/b)) if a and b else None for a,b in zip(dif[:-1],dif[1:])],richardson=[2*b-a for a,b in zip(v[:-1],v[1:])],consistent_sign=all(a*b>0 for a,b in zip(dif[:-1],dif[1:])))
