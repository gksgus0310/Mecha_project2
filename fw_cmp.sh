#!/bin/bash
# 펌웨어별 튜너 기준(3 / 2 / 1 %) 비교. 지금 피코에 올라간 펌웨어에서 실행.
#   ./fw_cmp.sh <이름>     결과: results_fw/<이름>/  (summary.txt, gains.txt)
# 1) ident → 이 모터의 최고속도·tau (궤적 속도 상한용, motor.txt는 끝나면 원래대로)
# 2) 1차 튜너를 개선 기준 3 % (원본), 2 %, 1 %로 축마다 60 s씩
# 3) 나온 게인마다 10 mm 스텝, 꺾은선, 원 실행 → 오버슈트, 추종오차, 윤곽오차
cd "$(dirname "$0")"
N=${1:?name}; R=results_fw/$N; rm -rf "$R"; mkdir -p "$R"
cp motor.txt "$R/motor_keep.txt"; cp gains.conf "$R/gains_keep.conf"
trap 'cp "$R/motor_keep.txt" motor.txt; cp "$R/gains_keep.conf" gains.conf' EXIT
make -s pi
f=$(sudo ./XY_CONTROL ident 50 3 | tail -1 | awk '{print $NF}'); mv "$f" "$R/"; python3 ident.py "$R/$f" > "$R/ident.txt" 2>&1
cat "$R/ident.txt"
for th in 3 2 1; do
    if [ $th = 3 ]; then T=AUTO_TUNE_PROJ.py
    else T=AUTO_TUNE_TH$th.py
         sed -e "s/improvement_threshold = 0.03/improvement_threshold = 0.0$th/" -e "/reason/s/3%/$th%/" AUTO_TUNE_PROJ.py > $T
    fi
    for ax in 1 2; do
        make -s axis$ax > /dev/null; mkdir -p "$R/t$th/axis$ax"
        python3 $T > "$R/t$th/axis$ax/tune.log" 2>&1
        mv results/tuning_*.csv ./*_P*_I*_D*.csv TUNE_*.html "$R/t$th/axis$ax/" 2>/dev/null
    done
    gx=$(grep 'Final gains' "$R/t$th/axis1/tune.log" | tr -d '[],' | awk '{print $3" "$4" "$5}')
    gy=$(grep 'Final gains' "$R/t$th/axis2/tune.log" | tr -d '[],' | awk '{print $3" "$4" "$5}')
    echo "$th $gx $gy" | tee -a "$R/gains.txt"
done
python3 traj.py path "L50,50 L0,25" --name fw_poly > /dev/null
python3 traj.py path "C10,0" --name fw_circle > /dev/null
python3 traj.py step 10 10 --time 3 > /dev/null
make -s pi
while read th x1 x2 x3 y1 y2 y3; do
    E="$R/eval_t$th"; mkdir -p "$E"
    sed -e "s/^POS_X .*/POS_X $x1 $x2 $x3/" -e "s/^POS_Y .*/POS_Y $y1 $y2 $y3/" "$R/gains_keep.conf" > "$E/gains.conf"
    echo "== t$th : X $x1 $x2 $x3 / Y $y1 $y2 $y3" >> "$R/summary.txt"
    for t in step_10_10 fw_poly fw_circle; do
        hold=0; [ $t = step_10_10 ] && hold=1
        mkdir -p "$E/$t"
        (cd "$E" && f=$(sudo ../../../XY_CONTROL pos ../../../traj/$t.csv $hold 2>/dev/null | tail -1 | awk '{print $NF}') && mv "$f" "$t/")
        f=$(ls "$E/$t"/2026*.csv | tail -1)
        echo "  -- $t" >> "$R/summary.txt"
        python3 plot_xy.py "$f" --path traj/${t}_path.csv --out "$E/$t/$t" --title "$N t$th $t" | grep -E "tracking|contour|step:" >> "$R/summary.txt"
    done
done < "$R/gains.txt"
cat "$R/summary.txt"
echo FW_DONE
