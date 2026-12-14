#!/bin/bash
# 5·7·8번 다시: 사다리꼴 없이 정속 5.0 mm/s (축마다 처음부터 5 mm/s로 움직이는 목표 = 속도 제한된 step). PID만, FF 없음
cd ~/mecha-project2; R=results_s2
for d in q5 q7 q8; do [ -d $R/$d ] && rm -rf $R/ref_trap20_$d && mv $R/$d $R/ref_trap20_$d; done
GX="215.84 0 10.792"; GY7="257.38 0 0"
python3 traj.py line 0,0 50,50 --vmax 7.0711 --amax 10000 --name q5_ramp > $R/q5_traj.txt 2>&1
run() {
    local n=$1 t=$2 h=$3; mkdir -p $R/$n
    sed -e "s/^POS_X .*/POS_X           $4/" -e "s/^POS_Y .*/POS_Y           $5/" gains.conf > $R/$n/gains.conf
    (cd $R/$n && f=$(sudo ../../XY_CONTROL pos ../../traj/$t.csv $h | tail -1 | awk '{print $NF}') && echo $f > run.txt)
    f=$(cat $R/$n/run.txt)
    python3 plot_xy.py $R/$n/$f --path traj/${t}_path.csv --out $R/$n/$n --title "$n" > $R/$n/plot.txt 2>&1
    echo "== $n (X $4 / Y $5)"; grep -E "tracking|contour" $R/$n/plot.txt
}
run q5 q5_ramp 1 "$GX" "$GX"
run q7 q5_ramp 1 "$GX" "$GY7"
python3 q8_compare.py $R/q5 $R/q7 traj/q5_ramp_path.csv $R/q8
echo Q58R_DONE
