#!/bin/bash
# 피드포워드 전후 비교 (1단계 결과·gains.conf는 건드리지 않음). 결과: ff_test/<설정>/<궤적>/
#   ./ff_compare.sh            (Pi, HILS)
# 설정: base = 1단계 게인(P만), ff = 같은 P + FF(ident), ff_p400 = P400 D8 + FF
set -e
cd "$(dirname "$0")"
make -s pi
# FF 값: 가장 최근 ident 50 % 결과에서 계산
F=$(ls -t results/ident/*ident_50*.csv | head -1)
FF=$(python3 ident.py "$F" | grep -oE "FF_[XY]  [0-9.]+  [0-9.]+")
FFX=$(echo "$FF" | awk '/FF_X/{print $2" "$3}')
FFY=$(echo "$FF" | awk '/FF_Y/{print $2" "$3}')
echo "FF from $F : X $FFX / Y $FFY"
POSX=$(awk '/^POS_X/{print $2" "$3" "$4}' gains.conf)
POSY=$(awk '/^POS_Y/{print $2" "$3" "$4}' gains.conf)

python3 traj.py trap 50 > /dev/null
python3 traj.py line 0,0 50,50 > /dev/null
python3 traj.py path "L50,50 L0,25" --name poly > /dev/null
python3 traj.py path "C10,0" --name circle > /dev/null

run_cfg() {   # name posx posy ffx ffy
    local name=$1 px=$2 py=$3 fx=$4 fy=$5
    mkdir -p "ff_test/$name"
    sed -e "s/^POS_X .*/POS_X $px/" -e "s/^POS_Y .*/POS_Y $py/" \
        -e "s/^FF_X .*/FF_X $fx/" -e "s/^FF_Y .*/FF_Y $fy/" gains.conf > "ff_test/$name/gains.conf"
    for t in trap_x50 line_0-0_50-50 poly circle; do
        mkdir -p "ff_test/$name/$t"
        (cd "ff_test/$name" && f=$(sudo ../../XY_CONTROL pos ../../traj/$t.csv | tail -1 | awk '{print $NF}') && mv "$f" "$t/")
        f=$(ls ff_test/$name/$t/2026*.csv | tail -1)
        python3 plot_xy.py "$f" --path traj/${t}_path.csv --out "ff_test/$name/$t/$t" --title "$name $t" | grep -E "tracking|contour"
    done
}
run_cfg base    "$POSX" "$POSY" "0 0" "0 0"
run_cfg ff      "$POSX" "$POSY" "$FFX" "$FFY"
run_cfg ff_p400 "400 0 8" "400 0 8" "$FFX" "$FFY"
echo FF_COMPARE_DONE
