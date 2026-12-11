#!/bin/bash
# FF 없이 게인만 바꿔 비교 (P / PID / PD). gains.conf는 건드리지 않음. 결과: pid_test/<설정>/<궤적>/
#   ./pid_compare.sh          (Pi, HILS)
#   ./pid_compare.sh sim      (PC 시뮬레이션, SIM_* 환경변수로 모터 지정)
set -e
cd "$(dirname "$0")"
if [ "$1" = "sim" ]; then make -s sim; BIN="../../XY_CONTROL_SIM"; OUT=pid_test_sim
else make -s pi; BIN="sudo ../../XY_CONTROL"; OUT=pid_test; fi
POSX=$(awk '/^POS_X/{print $2" "$3" "$4}' gains.conf)
POSY=$(awk '/^POS_Y/{print $2" "$3" "$4}' gains.conf)
python3 traj.py step 10 10 --time 3 > /dev/null
python3 traj.py line 0,0 50,50 > /dev/null
python3 traj.py path "C10,0" --name circle > /dev/null

run_cfg() {   # name posx posy
    local name=$1 px=$2 py=$3
    mkdir -p "$OUT/$name"
    sed -e "s/^POS_X .*/POS_X $px/" -e "s/^POS_Y .*/POS_Y $py/" \
        -e "s/^FF_X .*/FF_X 0 0/" -e "s/^FF_Y .*/FF_Y 0 0/" gains.conf > "$OUT/$name/gains.conf"
    for t in step_10_10 line_0-0_50-50 circle; do
        mkdir -p "$OUT/$name/$t"
        (cd "$OUT/$name" && f=$($BIN pos ../../traj/$t.csv 1 2>/dev/null | tail -1 | awk '{print $NF}') && mv "$f" "$t/")
        f=$(ls $OUT/$name/$t/2026*.csv | tail -1)
        echo "[$name $t]"
        python3 plot_xy.py "$f" --path traj/${t}_path.csv --out "$OUT/$name/$t/$t" --title "$name $t" | grep -E "step:|tracking|contour"
    done
}
run_cfg P   "$POSX" "$POSY"
run_cfg PID "200 100 4" "200 100 4"
run_cfg PD  "400 0 8" "400 0 8"
echo PID_COMPARE_DONE
