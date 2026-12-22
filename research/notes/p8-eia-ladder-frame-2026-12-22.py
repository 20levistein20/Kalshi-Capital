# Fit a normal to the KXEIACRUDEW-26DEC23 ladder quotes read from the public connector get_event_odds
# at 2026-12-22T07:18:56Z (bid, ask in dollars, "above X" thresholds). Read-only; no look-ahead.
import math
Q={417:(.92,.93),418:(.88,.89),419:(.81,.82),420:(.71,.73),421:(.59,.63),422:(.46,.51),
   423:(.38,.40),424:(.28,.29),425:(.19,.21),426:(.12,.13),427:(.07,.08),428:(.03,.04)}
def cdf(z): return 0.5*(1+math.erf(z/math.sqrt(2)))
mids={k:(a+b)/2 for k,(a,b) in Q.items()}
best=None
for c10 in range(4150,4300):
    c=c10/10
    for s10 in range(15,80):
        s=s10/10
        sse=sum((1-cdf((k-c)/s)-m)**2 for k,m in mids.items())
        if best is None or sse<best[0]: best=(sse,c,s)
print("fit centre %.1f sd %.1f rms %.4f"%(best[1],best[2],math.sqrt(best[0]/len(mids))))
_,c,s=best
fee=lambda p:0.07*p*(1-p)
print("rung  mid  fit  yes_ask_edge  no_ask_edge (c, after taker fee, before spread already in ask)")
for k,(b,a) in sorted(Q.items()):
    f=1-cdf((k-c)/s)
    ey=100*(f-a-fee(a)); en=100*((1-f)-(1-b)-fee(1-b))
    print(k,"%.3f %.3f %6.2f %6.2f"%((a+b)/2,f,ey,en))
