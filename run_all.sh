#!/bin/bash
# 1단계 2~7번 + 2단계 예시를 한 번에 실행하고 그래프까지 만든다.
#   Pi (HILS):        ./run_all.sh          (XY_CONTROL을 sudo로 실행)
#   PC 시뮬레이션:     ./run_all.sh sim      (라파/피코 없이)
# 결과: results/<문제>/ 에 CSV와 PNG. 1번(게인)은 README의 자동 튜닝 절차로 먼저 gains.conf에 넣는다.
set -e
cd "$(dirname "$0")"
if [ "$1" = "sim" ]; then
    make -s sim
    BIN="./XY_CONTROL_SIM"
    OUT=results_sim
else
    make -s pi
    BIN="sudo ./XY_CONTROL"
    OUT=results
fi

python3 traj.py step 10 10 --time 3
python3 traj.py velstep 3 3 --time 3
python3 traj.py step 50 50
python3 traj.py trap 50 --vmax 4 --amax 20
python3 traj.py line 0,0 50,50 --vmax 4 --amax 20
python3 traj.py poly 0,0 50,50 0,25 --vmax 4 --amax 20
python3 traj.py circle --start 0,0 --center 10,0 --vmax 4 --amax 20

run() {
    local name=$1; shift
    local f
    f=$($BIN "$@" | tail -1 | awk '{print $NF}')
    mkdir -p "$OUT/$name"
    mv "$f" "$OUT/$name/"
    python3 plot_xy.py "$OUT/$name/$f" --out "$OUT/$name/$name" --title "$name"
}

run Q2_position_step   pos traj/step_10_10.csv 1
run Q3_velocity_step   vel traj/velstep_3_3.csv 1
run Q4_step_no_interp  pos traj/step_50_50.csv 0
run Q5_trapezoid_x     pos traj/trap_x50.csv
run Q6_Q7_linear_interp pos traj/line_0-0_50-50.csv
run S2_poly_example    pos traj/poly_0-0_50-50_0-25.csv
run S2_circle_example  pos traj/circle_c10-0_r10.csv
echo "done -> $OUT/"
