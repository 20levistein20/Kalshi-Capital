"""Live quotes read with the Kalshi connector get_market at 2026-12-24T00:23:12Z (public read), WTI 12-24 print.
W B81.50 yes 0.38 x500 / 0.39 x50 ; D T80.99 yes 0.59 x500 / 0.60 x52 ; D T81.99 yes 0.25 x62 / 0.26 x515.
Bucket [81.00,81.99] == D(>80.99) - D(>81.99). L2 = sell the weekly bucket (buy its NO) + buy YES D(>80.99) + buy NO D(>81.99): pays exactly $2."""
import math
def fee(C,p): return math.ceil(round(0.07*C*p*(1-p)*100,6))/100
def fee_exact(C,p): return 0.07*C*p*(1-p)
legs = [('W B81.50 NO ask', 0.62, 500), ('D T80.99 YES ask', 0.60, 52), ('D T81.99 NO ask (1-0.25 bid)', 0.75, 62)]
n = min(s for _,_,s in legs); cost = sum(p for _,p,_ in legs)
print('size', n, 'cost per set', round(cost,2), 'gross', round((2-cost)*100,2), 'c')
f = sum(fee(n,p) for _,p,_ in legs); fx = sum(fee_exact(n,p) for _,p,_ in legs)
print('fees (ceil to cent per order) $%.2f = %.2fc/ct ; unrounded formula $%.4f = %.2fc/ct' % (f, f/n*100, fx, fx/n*100))
print('net per contract (engine ceil): %.2fc ; total $%.2f ; (unrounded: %.2fc)' % ((2-cost)*100 - f/n*100, n*(2-cost)-f, (2-cost)*100 - fx/n*100))
# maker-assisted: rest the weekly leg as a YES offer at 0.39 (= NO bid 0.61), no maker fee (snapshot fee flag ["k",1.0,0]; schedule text ambiguous)
cost_m = 0.61 + 0.60 + 0.75; fm = fee(n,0.60)+fee(n,0.75)
print('maker-assisted: gross %.2fc, fees on two daily legs %.2fc/ct, net %.2fc/ct if filled before any adverse move, total $%.2f' % ((2-cost_m)*100, fm/n*100, (2-cost_m)*100 - fm/n*100, ((2-cost_m)*n - fm)))
