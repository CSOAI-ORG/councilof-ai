import hashlib,json
from fractions import Fraction as Q
def converges(exponent):
    return exponent < 1
def classify(a):
    return {"alpha":str(a),"energy_integral":converges(2*a),
            "gronwall_integral":converges(4*a)}
rows=[classify(Q(1,5)),classify(Q(1,4)),classify(Q(1,3)),classify(Q(1,2))]
assert [(r["energy_integral"],r["gronwall_integral"]) for r in rows]==[(True,True),(True,False),(True,False),(False,False)]
# Exact differentiation of log(a)=-3*b*(1-(1-t)^(1/3)),
# in units of b>0, yields coefficient -1 and time exponent -2/3.
power=Q(1,3); coeff=Q(3)*power*(-1); rate=power-1
assert coeff==-1 and rate==-2*power
# Lp norm scaling of a*r^(-3/2)U(x/r); exact exponents.
powers={str(p):str(Q(3,p)-Q(3,2)) for p in (2,6)}
assert powers=={"2":"0","6":"-1"}
# Gradient has one more inverse radius than L2.
assert Q(powers["2"])-1==Q(-1)
result={"scope":"kinematic witness only, not a Navier-Stokes solution","family":rows,
        "log_amplitude_derivative":{"coefficient_in_b":str(coeff),"one_minus_t_power":str(rate)},
        "lp_norm_radius_exponents":powers}
print(json.dumps(result,sort_keys=True,separators=(",",":")))
