import csv,sys,glob,collections
for path in sys.argv[1:]:
    rows=[r for r in csv.DictReader(open(path)) if r['score']]
    print('==',path.split('/')[-2], 'runs',len(rows),'elapsed %.0f s'%float(rows[-1]['elapsed_s']))
    g=collections.defaultdict(list)
    for r in rows:
        k=(round(float(r['P']),2),round(float(r['I']),3),round(float(r['D']),3)); g[k].append(float(r['score']))
    for k,v in sorted(g.items(), key=lambda kv: min(kv[1])):
        print('  P %9.2f I %7.3f D %8.3f  n=%3d  mean %.4f  min %.4f  max %.4f'%(*k,len(v),sum(v)/len(v),min(v),max(v)))
    best=[]; b=1e9
    for r in rows:
        if 'best' in r['reason'] and 'new best' in r['reason'] or 'first valid best' in r['reason']: best.append((r['run'],r['P'],r['I'],r['D'],r['score']))
    print('  new-best events:',best)
    print('  last reason:',rows[-1]['reason'][:160])
