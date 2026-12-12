import csv,sys,glob,math
def load(p):
    rows=[l for l in open(p) if not l.startswith('#')]
    R=list(csv.DictReader(rows)); return [{k:float(v) for k,v in r.items()} for r in R]
def metr(t,y,ref=10.0):
    os_=max(0,(max(y)-ref)/ref*100); st=None
    for i in range(len(y)):
        if all(abs(v-ref)<=0.02*ref for v in y[i:]): st=t[i]; break
    return os_,st,abs(y[-1]-ref)
d=sys.argv[1]
for s in ('g3','g1'):
    print('==',s)
    for p in sorted(glob.glob(d+'/'+s+'/*.csv')):
        R=load(p); t=[r['t'] for r in R]; x=[r['x'] for r in R]; y=[r['y'] for r in R]
        dd=[a-b for a,b in zip(x,y)]; i=max(range(len(dd)),key=lambda k:abs(dd[k]))
        ox,sx,ex=metr(t,x); oy,sy,ey=metr(t,y)
        rms=math.sqrt(sum(v*v for v in dd)/len(dd)); fin=abs(dd[-1])
        print('  max|x-y| %.3f mm @%.2fs  RMS %.3f  final %.4f | X os %.2f%% settle %.2f | Y os %.2f%% settle %.2f'%(abs(dd[i]),t[i],rms,fin,ox,sx,oy,sy))
