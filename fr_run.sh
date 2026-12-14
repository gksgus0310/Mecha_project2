#!/bin/bash
# 주파수 응답 튜닝 비교 (추가 자료): 측정 → 설계 → 2단계 예제를 기본 PID와 비교. gains.conf는 건드리지 않는다.
#   ./fr_run.sh            (Pi, HILS)      ./fr_run.sh sim  (PC 시뮬레이터)
#   기본(base) = 1차 자동 튜너 P (BASE_X, BASE_Y 로 바꿀 수 있음), fr = 주파수 응답 설계 PD
set -e
cd "$(dirname "$0")"
if [ "$1" = sim ]; then make -s sim; BIN=$PWD/XY_CONTROL_SIM; else make -s pi; BIN="sudo $PWD/XY_CONTROL"; fi
BASE_X=${BASE_X:-261.1}; BASE_Y=${BASE_Y:-227.62}
R=results_fr; rm -rf $R; mkdir -p $R/measure

# 1) 주파수 응답 측정: P만 (I = D = 0)
python3 fr_tune.py gen > $R/gen.txt
sed -e "s/^POS_X .*/POS_X $BASE_X 0 0/" -e "s/^POS_Y .*/POS_Y $BASE_Y 0 0/" gains.conf > $R/measure/gains.conf
for f in traj/fr_*Hz.csv; do (cd $R/measure && $BIN pos ../../$f 0.5 > /dev/null 2>&1); done

# 2) 분석·설계
python3 fr_tune.py analyze $R/measure/*_pos_fr_*Hz.csv | tee $R/analyze.txt
mv fr_bode.png $R/ 2>/dev/null || true
FRX=$(awk '/^POS_X/{print $2" "$3" "$4}' $R/analyze.txt)
FRY=$(awk '/^POS_Y/{print $2" "$3" "$4}' $R/analyze.txt)

# 3) 예제: 꺾은선, 원, 10 mm 스텝
python3 traj.py path "L50,50 L0,25" --name poly > /dev/null
python3 traj.py path "C10,0" --name circle > /dev/null
python3 traj.py step 10 10 --time 3 > /dev/null
run_cfg() {   # name posx posy
    local name=$1 px=$2 py=$3
    mkdir -p "$R/$name"
    sed -e "s/^POS_X .*/POS_X $px/" -e "s/^POS_Y .*/POS_Y $py/" gains.conf > "$R/$name/gains.conf"
    for t in poly circle step_10_10; do
        mkdir -p "$R/$name/$t"
        hold=0; [ $t = step_10_10 ] && hold=1
        (cd "$R/$name" && f=$($BIN pos ../../traj/$t.csv $hold 2>/dev/null | tail -1 | awk '{print $NF}') && mv "$f" "$t/")
        f=$(ls $R/$name/$t/2026*.csv | tail -1)
        echo "== $name $t" >> $R/summary.txt
        python3 plot_xy.py "$f" --path traj/${t}_path.csv --out "$R/$name/$t/$t" --title "$name $t" \
            | grep -E "tracking|contour|step:" >> $R/summary.txt
    done
}
run_cfg base "$BASE_X 0 0" "$BASE_Y 0 0"
run_cfg fr   "$FRX" "$FRY"
echo; cat $R/summary.txt
echo FR_RUN_DONE
