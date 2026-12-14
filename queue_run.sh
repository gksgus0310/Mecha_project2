#!/bin/bash
# 2단계 대기열 실행기: queue.txt에 문제 한 줄이 추가되는 즉시 순서대로 실행 (HILS가 쉬지 않게, 동시 실행 없음)
#   setsid nohup ./queue_run.sh > queue_run.log 2>&1 &      (켜두기)
#   echo 'q1 | path "L50,50 L0,25"' >> queue.txt               (문제 넣기, 형식은 batch_run.sh와 같음)
#   echo STOP >> queue.txt                                     (끄기)
# 결과: results_s2/<이름>/, 요약 results_s2/summary.md, 진행 results_s2/queue_status.txt
cd "$(dirname "$0")"
Q=queue.txt; R=${1:-results_s2}; mkdir -p "$R"; touch "$Q"
DONE="$R/.qdone"; [ -f "$DONE" ] || echo 0 > "$DONE"
echo "queue runner start $(date +%T)" >> "$R/queue_status.txt"
while true; do
    mapfile -t L < <(grep -v '^[[:space:]]*$' "$Q" | grep -v '^[[:space:]]*#')
    d=$(cat "$DONE")
    if [ "${#L[@]}" -gt "$d" ]; then
        line=${L[$d]}
        if [ "$(echo "$line" | xargs)" = STOP ]; then echo "STOP $(date +%T)" >> "$R/queue_status.txt"; echo $((d + 1)) > "$DONE"; exit 0; fi
        echo "$line" > "$R/.qline"
        echo "start $(date +%T) : $line" >> "$R/queue_status.txt"
        ./batch_run.sh "$R/.qline" "$R" >> "$R/queue_run_detail.log" 2>&1
        echo "done  $(date +%T) : ${line%%|*}" >> "$R/queue_status.txt"
        echo $((d + 1)) > "$DONE"
    else
        sleep 1
    fi
done
