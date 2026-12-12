import csv,sys,collections
for p in sys.argv[1:]:
    g=collections.defaultdict(list)
    for r in csv.DictReader(open(p)):
        if not r['score']: continue
        k=(round(float(r['P']),2),round(float(r['I']),3),round(float(r['D']),3))
        f=lambda x: float(x) if x not in ('','None') else float('nan')
        g[k].append((f(r['score']),f(r['rise_time']),f(r['overshoot_percent']),f(r['settling_time']),f(r['steady_state_error'])))
    print('==',p.split('/')[-3],p.split('/')[-2])
    for k,v in g.items():
        if k[0]>1000 or k[0]<100: continue
        n=len(v); m=[sum(x[i] for x in v)/n for i in range(5)]
        print('  P %7.2f I %6.2f D %6.2f n=%2d score %.4f rise %.3f os %.2f%% settle %.3f sse %.4f'%(*k,n,*m))
