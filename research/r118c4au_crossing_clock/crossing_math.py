def eligible_split(energies,ratio,cut):
    if len(energies)<2 or ratio<=0 or cut<=0: return False
    cls=[e>=cut for e in energies]
    after=[e*ratio>=cut for e in energies]
    return len(set(cls))==1 and len(set(after))>1
