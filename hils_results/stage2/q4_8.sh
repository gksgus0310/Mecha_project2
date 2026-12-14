#!/bin/bash
# 2단계 4~8번 (평가 펌웨어, PID 위치 피드백만, FF 없음)
cd ~/mecha-project2
R=results_s2; mkdir -p $R
GX="215.84 0 10.792"; GY7="257.38 0 0"
make -s pi
python3 traj.py step 10 0 --time 3 --name q4_step > /dev/null
python3 traj.py line 0,0 50,50 --vmax 7.0711 --name q5_line > $R/q5_traj.txt 2>&1
run() {  # 이름 traj hold gx gy
    local n=$1 t=$2 h=$3; mkdir -p $R/$n
    sed -e "s/^POS_X .*/POS_X           $4/" -e "s/^POS_Y .*/POS_Y           $5/" gains.conf > $R/$n/gains.conf
    (cd $R/$n && f=$(sudo ../../XY_CONTROL pos ../../traj/$t.csv $h | tail -1 | awk '{print $NF}') && echo $f > run.txt)
    f=$(cat $R/$n/run.txt)
    P=""; [ -f traj/${t}_path.csv ] && P="--path traj/${t}_path.csv"
    python3 plot_xy.py $R/$n/$f $P --out $R/$n/$n --title "$n" > $R/$n/plot.txt 2>&1
    echo "== $n (X $4 / Y $5)"; grep -E "tracking|contour|step:" $R/$n/plot.txt
}
run q4 q4_step 1 "$GX" "$GX"
run q5 q5_line 1 "$GX" "$GX"
run q7 q5_line 1 "$GX" "$GY7"
python3 q8_compare.py $R/q5 $R/q7 traj/q5_line_path.csv $R/q8
echo Q48_DONE
