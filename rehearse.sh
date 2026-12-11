#!/bin/bash
# 12/14 리허설: 지금 피코에 올라간 펌웨어에서 ident → FF 재측정 → 2단계 예시 (FF 없이 / FF) 실행
#   ./rehearse.sh <이름>        결과: rehearsal/<이름>/
# P 게인은 gains.conf(1단계 튜닝값) 그대로. gains.conf와 motor.txt는 바꾸지 않는다.
set -e
cd "$(dirname "$0")"
L=${1:?name}
R=rehearsal/$L
rm -rf "$R"; mkdir -p "$R"
make -s pi
[ -f motor.txt ] && cp motor.txt "$R/motor.txt.bak"

f=$(sudo ./XY_CONTROL ident 50 3 | tail -1 | awk '{print $NF}')
mv "$f" "$R/"
python3 ident.py "$R/$f" | tee "$R/ident.txt"
cp motor.txt "$R/motor.txt"
FFX=$(grep -oE 'FF_X +[0-9.]+ +[0-9.]+' "$R/ident.txt" | awk '{print $2" "$3}')
FFY=$(grep -oE 'FF_Y +[0-9.]+ +[0-9.]+' "$R/ident.txt" | awk '{print $2" "$3}')
echo "FF X $FFX / Y $FFY"
[ -n "$FFX" ] && [ -n "$FFY" ] || { echo 'FF parse failed'; exit 1; }

python3 traj.py path "L50,50 L0,25" --name poly | grep -i warn || true
python3 traj.py path "C10,0" --name circle | grep -i warn || true

for cfg in base ff; do
    mkdir -p "$R/$cfg"
    if [ $cfg = ff ]; then fx=$FFX; fy=$FFY; else fx="0 0"; fy="0 0"; fi
    sed -e "s/^FF_X .*/FF_X $fx/" -e "s/^FF_Y .*/FF_Y $fy/" gains.conf > "$R/$cfg/gains.conf"
    for t in poly circle; do
        (cd "$R/$cfg" && f=$(sudo ../../../XY_CONTROL pos ../../../traj/$t.csv | tail -1 | awk '{print $NF}') && mkdir -p $t && mv "$f" $t/)
        f=$(ls $R/$cfg/$t/2026*.csv | tail -1)
        echo "[$L $cfg $t]"
        python3 plot_xy.py "$f" --path traj/${t}_path.csv --out "$R/$cfg/$t/$t" --title "$L $cfg $t" | grep -E "tracking|contour"
    done
done
[ -f "$R/motor.txt.bak" ] && cp "$R/motor.txt.bak" motor.txt
echo REHEARSE_DONE
