#!/bin/bash
# 2단계 문제 일괄 실행 (사람 손 없이 이어서): 경로 생성 → HILS 실행 → 그래프·윤곽오차 → 요약
#   ./batch_run.sh problems.txt [결과폴더]        (PC 시뮬레이터: SIM=1 ./batch_run.sh ...)
# problems.txt 한 줄 = 문제 하나:   이름 | traj.py 인자 | (선택) 끝난 뒤 대기 초
#   q1 | path "L50,50 L0,25"
#   q2 | path "C10,0" --duration 12
#   q3 | velstep 3 3 --time 3
#   q4 | step 50 50
#   # 으로 시작하면 건너뜀. velstep은 속도제어(vel), 나머지는 위치제어(pos). 게인은 gains.conf 그대로.
cd "$(dirname "$0")"
LIST=${1:?problems.txt}; R=${2:-results_s2}
mkdir -p "$R"
if [ "$SIM" = 1 ]; then make -s sim; BIN="$PWD/XY_CONTROL_SIM"; else make -s pi; BIN="sudo $PWD/XY_CONTROL"; fi
cp gains.conf "$R/gains.conf"; cp motor.txt "$R/motor.txt" 2>/dev/null; cat "$LIST" >> "$R/problems.txt"
S="$R/summary.md"
if [ ! -f "$S" ]; then
    echo "# 2단계 결과 ($(date '+%m/%d %H:%M'))" > "$S"
    echo "게인: $(grep '^POS_X' gains.conf | xargs) / $(grep '^POS_Y' gains.conf | xargs)" >> "$S"
fi
while IFS='|' read -r name args hold; do
    name=$(echo "$name" | xargs); hold=$(echo "$hold" | xargs)
    [ -z "$name" ] && continue; [[ "$name" == \#* ]] && continue
    args=$(echo "$args" | sed 's/^ *//; s/ *$//')
    kind=${args%% *}; mode=pos; [ "$kind" = velstep ] && mode=vel
    [ -z "$hold" ] && hold=1
    D="$R/$name"; mkdir -p "$D"
    echo "== $name : $args"
    if ! eval python3 traj.py $args --name "$name" > "$D/traj.txt" 2>&1; then
        echo "   traj 실패:"; cat "$D/traj.txt"; echo "## $name : $args → traj 실패" >> "$S"; continue
    fi
    grep -E "vmax|peak|rows|경고|WARN" "$D/traj.txt" | sed 's/^/   /'
    f=$($BIN $mode "traj/$name.csv" "$hold" 2>/dev/null | tail -1 | awk '{print $NF}')
    [ -f "$f" ] || { echo "   실행 실패"; echo "## $name : 실행 실패" >> "$S"; continue; }
    mv "$f" "$D/"
    P=""; [ -f "traj/${name}_path.csv" ] && P="--path traj/${name}_path.csv"
    python3 plot_xy.py "$D/$f" $P --out "$D/$name" --title "$name" > "$D/plot.txt" 2>&1
    { echo; echo "## $name : $args"; grep -E "tracking|contour|step:|target" "$D/plot.txt" | sed 's/^ */- /'; } >> "$S"
    grep -E "tracking|contour|step:|target" "$D/plot.txt" | sed 's/^/   /'
done < "$LIST"
echo; echo "요약: $S  (문제별 그래프·CSV: $R/<이름>/)"
