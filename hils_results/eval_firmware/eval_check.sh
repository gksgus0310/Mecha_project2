#!/bin/bash
cd ~/mecha-project2; R=results_eval/check; rm -rf $R; mkdir -p $R
python3 traj.py path "L50,50 L0,25" --name eval_poly > $R/traj_poly.txt 2>&1
python3 traj.py path "C10,0" --name eval_circle > $R/traj_circle.txt 2>&1
python3 traj.py step 10 10 --time 3 > /dev/null
for t in step_10_10 eval_poly eval_circle; do
  hold=0; [ $t = step_10_10 ] && hold=1; mkdir -p $R/$t
  f=$(sudo ./XY_CONTROL pos traj/$t.csv $hold | tail -1 | awk '{print $NF}'); mv "$f" $R/$t/
  echo "== $t" >> $R/summary.txt
  python3 plot_xy.py $R/$t/$f --path traj/${t}_path.csv --out $R/$t/$t --title "eval $t" | grep -E 'tracking|contour|step:' >> $R/summary.txt
done
echo CHECK_DONE >> $R/summary.txt
