# A replayable limit of two Navier–Stokes estimates

**Energy-only baseline.** Smooth, divergence-free, mean-zero fields on the three-torus can satisfy the exact unforced energy balance on every interval inside [0,1) while their time integral of the fourth power of the spatial L6 norm diverges at time 1.

**Limit.** These are kinematic fields; the momentum equation is not imposed. This is not a singular Navier–Stokes solution, a new regularity theorem, or a claim to solve the Clay problem. It proves that a specific energy-only inference cannot work. See [the official Clay problem description](https://www.claymath.org/wp-content/uploads/2022/06/navierstokes.pdf).

## The construction

Pick any nonzero smooth compactly supported solenoidal field U in the unit ball in R³, for example the curl of (0,0,φ), for a suitably chosen smooth radial bump φ. In particular U has zero spatial mean. Choose a centre x₀ and a length r₀ small enough that the rescaled supports stay inside one coordinate chart of the flat torus. For 0 ≤ t < 1 put

    r(t) = r₀(1−t)^(1/3)
    b = ν ||∇U||₂² / (r₀² ||U||₂²)  > 0
    a(t) = exp[−3b(1−(1−t)^(1/3))]
    u(t,x) = a(t) r(t)^(−3/2) U((x−x₀)/r(t)).

Extend by zero outside the chart. This extension is smooth for t<1, with divergence and mean zero. Spatial changes of variables give

    ||u||₂² = a² ||U||₂²
    ||∇u||₂² = a² r⁻² ||∇U||₂²
    ||u||₆ = a r⁻¹ ||U||₆.

Since a'/a = −b(1−t)^(−2/3), direct substitution gives (1/2)d||u||₂²/dt + ν||∇u||₂² = 0. The amplitude stays between exp(−3b) and 1, so the time integral of ||u||₆² is finite (exponent 2/3), but that of ||u||₆⁴ is infinite (exponent 4/3). This rules out deducing the latter from incompressibility, mean zero and even exact energy balance alone.

## Why this is the boundary

The enstrophy estimate, with Y=||∇u||₂² and Z=||Δu||₂², has a term C||u||₆ Y^(1/4) Z^(3/4). Scaled Young's inequality gives (ν/2)Z + C'ν⁻³||u||₆⁴Y. Gronwall then needs the fourth-power time integral, not the second-power one. Something beyond the bare energy balance, such as a consequence of the actual momentum equation, has to supply the difference.

## Stronger boundary: energy balance plus the usual enstrophy inequality

This addendum strengthens the previous witness. It is still kinematic, not a solution or counterexample to Navier–Stokes.

Keep U, r₀, b and the definition of u from the first proof, but put τ=1−t and now set r=r₀τ^(2/5) and a=A exp[-5b(1−τ^(1/5))]. The initial amplitude A is free. Since a'/a=−bτ^(−4/5), the same exact energy balance holds. Put G=||∇U||₂², D=||ΔU||₂² and L=||U||₆; all are positive. Then

    Y = ||∇u||₂² = a²G r⁻²
    Z = ||Δu||₂² = a²D r⁻⁴
    V = ||u||₆ = aL r⁻¹.

The exact derivative is Y' = Y[(4/5)τ⁻¹ − 2bτ^(−4/5)]. Dropping the negative term and using 0<τ≤1 gives

    (1/2)Y' + νZ ≤ K a² τ^(−9/5),
    K = (2/5)G r₀⁻² + νD r₀⁻⁴.

On the other side the expression is exactly

    C V Y^(1/4) Z^(3/4) = C B a³ τ^(−9/5),
    B = L G^(1/4) D^(3/4) r₀^(−9/2).

For any fixed C>0 choose A ≥ e^(5b)K/(CB); then a≥K/(CB) and the original, unabsorbed enstrophy inequality holds throughout [0,1). Nevertheless Y diverges like τ^(−4/5), while V² is integrable and V⁴ is not. Thus these two standard estimates *together* do not rule out concentration. A proof must use information beyond these two scalar inequalities.

The exact-arithmetic companion checks the exponents in the comparison. The analytic construction and amplitude inequality above are separate from that arithmetic check. This does not establish that any actual Navier–Stokes solution concentrates.

## Replay and outside review

Run `python3 check_energy.py` and `python3 check_two_inequalities.py` with standard Python 3. Expected SHA-256s of stdout, including its final line break:

- Energy-only: `2128ca6743eebdc4509e2a2f822ee5f60b012bddfb84f4139344c3832baddffa`
- Two-estimate: `0d019cd4bd050fb0e4b206111f2d84686cf4b010abe548678c06b0735497ed97`

For both cases the balance holds up to any t<1, not through strong continuation at t=1. The exact arithmetic checks the derivative exponents, norm scaling exponents, both endpoint thresholds and two comparison branches. It does not itself certify the PDE or replace reading the analytic proof above. Network-disabled Podman and native M4 produced identical output. No outside reproduction or human sign-off is claimed.

Related work: [Terence Tao, *Finite time blowup for an averaged three-dimensional Navier–Stokes equation*, §1.1](https://arxiv.org/abs/1402.0290) shows a broader, distinct obstruction using a modified equation that preserves the energy identity. This note is an explicit kinematic exercise for two stated estimates, not a new general obstruction.

**Review request:** Please try to find an error in the construction, the norm scaling, or the inference limit. Return the claim you checked, the output hash and any objection. Do not treat a successful script run as a proof of the Clay problem.
