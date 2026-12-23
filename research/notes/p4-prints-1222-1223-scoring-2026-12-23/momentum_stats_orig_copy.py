# python3 research/notes/p4-aaa-history-2026-12-22/momentum_stats.py  (from repo root)
import csv, statistics as st
D='research/notes/p4-aaa-history-2026-12-22/'
def load(f): return {x['date']:float(x['mid']) for x in csv.DictReader(open(D+f))}
for name,s in (('gas',load('gas_prints.csv')),('diesel',load('diesel_prints.csv'))):
    k=sorted(s); v=[s[x] for x in k]
    ch=[(v[i+1]-v[i])*100 for i in range(len(v)-1)]; n=len(ch); m=st.mean(ch)
    ac=sum((ch[i]-m)*(ch[i+1]-m) for i in range(n-1))/sum((c-m)**2 for c in ch)
    pr=[(st.mean(ch[i-4:i+1]),ch[i+1]) for i in range(4,n-1)]
    mp=st.mean(p for p,_ in pr); mq=st.mean(q for _,q in pr)
    b=sum((p-mp)*(q-mq) for p,q in pr)/sum((p-mp)**2 for p,_ in pr)
    p7=[((v[i]-v[i-7])*100,(v[i+7]-v[i])*100) for i in range(7,len(v)-7)]
    a=st.mean(p for p,_ in p7); c=st.mean(q for _,q in p7)
    b7=sum((p-a)*(q-c) for p,q in p7)/sum((p-a)**2 for p,_ in p7)
    print(name,len(k),k[0],k[-1],'mean %.2f sd %.2f'%(m,st.pstdev(ch)),'up',sum(x>0.25 for x in ch),'down',sum(x<-0.25 for x in ch),
          'ac1 %.2f beta5 %.2f beta7 %.2f next7 mean %.2f sd %.2f'%(ac,b,b7,c,st.pstdev([q for _,q in p7])))
