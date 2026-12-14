#!/bin/bash
# 주파수 응답 PD + 두 축 루프 이득(K*P) 맞춤: X는 설계값, Y의 P는 K_X*P_X/K_Y
cd ~/mecha-project2; R=results_fr; name=fr_match
mkdir -p $R/$name
sed -e 's/^POS_X .*/POS_X 247.3 0 16.0/' -e 's/^POS_Y .*/POS_Y 212.1 0 11.0/' gains.conf > $R/$name/gains.conf
for t in poly circle step_10_10; do
  mkdir -p $R/$name/$t; hold=0; [ $t = step_10_10 ] && hold=1
  (cd $R/$name && f=$(sudo ../../XY_CONTROL pos ../../traj/$t.csv $hold 2>/dev/null | tail -1 | awk '{print $NF}') && mv "$f" $t/)
  f=$(ls $R/$name/$t/2026*.csv | tail -1)
  echo "== $name $t" >> $R/summary.txt
  python3 plot_xy.py "$f" --path traj/${t}_path.csv --out $R/$name/$t/$t --title "$name $t" | grep -E 'tracking|contour|step:' >> $R/summary.txt
done
echo MATCH_DONE >> $R/summary.txt
