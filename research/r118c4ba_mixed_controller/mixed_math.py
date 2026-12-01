def score(g,r,tg,tr):
    if tg<=0 or tr<=0 or g<0 or r<0:raise ValueError('mixed domain')
    return max(g/tg,r/tr)
