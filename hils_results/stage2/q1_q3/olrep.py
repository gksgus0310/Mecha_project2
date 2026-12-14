import sys, glob
import numpy as np
src = open('openloop.py', encoding='utf-8').read().split('out = Path(sys.argv[1])')[0]
exec(src)
rows = {}
for p in sorted(glob.glob('results_s2/q1_q3/*ident_*.csv')):
    d = load(p); t = d['t']; duty = float(d['ux'][1])
    for ax in ('x', 'y'):
        vss, tau = fit(t, d[ax] - d[ax][0]); rows.setdefault((duty, ax), []).append((vss, tau))
out = ['', '## 반복 측정 (평균 ± 표준편차)', '', '| PWM | 축 | 정상속도 [mm/s] | τ [ms] | 횟수 |', '| --- | --- | --- | --- | --- |']
for (duty, ax), v in sorted(rows.items()):
    a = np.array(v)
    name = '모터1(X)' if ax == 'x' else '모터2(Y)'
    out.append(f"| {duty:.0f} % | {name} | {a[:,0].mean():.3f} ± {a[:,0].std():.3f} | {a[:,1].mean()*1000:.0f} ± {a[:,1].std()*1000:.0f} | {len(a)} |")
for ax, name in (('x', '모터1(X)'), ('y', '모터2(Y)')):
    taus = np.array([t for (du, a2), v in rows.items() if a2 == ax for _, t in v])
    out.append(f"- {name} τ 전체: 평균 {taus.mean()*1000:.0f} ms, 범위 {taus.min()*1000:.0f}~{taus.max()*1000:.0f} ms ({len(taus)}회)")
open('results_s2/q1_q3/result.md', 'a', encoding='utf-8').write('\n'.join(out) + '\n')
print('\n'.join(out))
