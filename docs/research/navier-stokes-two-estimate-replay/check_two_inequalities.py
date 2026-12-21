import json
from fractions import Fraction as Q
a=Q(2,5)
d=1-2*a
assert d>0 and -d/d==-1 and d-1==-2*a
Y=2*a
Z=4*a
lhs=max(Y+1,Z)
rhs=a+Y/4+Q(3,4)*Z
assert lhs==rhs==Q(9,5)
assert 2*a<1<4*a and Y>0
print(json.dumps(dict(alpha=str(a),energy_power=str(2*a),gronwall_power=str(4*a),enstrophy_power=str(Y),enstrophy_inequality_rhs_power=str(rhs),scope='kinematic; no momentum equation'),sort_keys=True,separators=(',',':')))
