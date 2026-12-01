from crossing_math import eligible_split
assert eligible_split([13.60001,13.60003],13.6/13.600019,13.6)
assert not eligible_split([14.,15.],.999,13.6)
assert not eligible_split([13.5,13.7],.999,13.6)
print('same-current-class cutoff test passed')
