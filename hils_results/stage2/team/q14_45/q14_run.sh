#!/bin/bash
# 14번 재실행: 원 출발점을 45° 위치로 (중심 (17.678,17.678), 출발 (0,0)) -> 출발 접선이 두 축에 같이 걸림
cd ~/mecha-project2; R=results_s2/team; mkdir -p $R
cp gains.conf $R/gains_q14_keep.conf
trap 'cp $R/gains_q14_keep.conf gains.conf' EXIT
sed -e "s/^POS_Y .*/POS_Y           251.0 0 12.55/" $R/gains_q14_keep.conf > gains.conf
printf 'q14_45_a2  | path "C17.678,17.678" --vmax 5 --amax 2\nq14_45_a50 | path "C17.678,17.678" --vmax 5 --amax 50\n' > $R/q14_list.txt
./batch_run.sh $R/q14_list.txt $R/q14_45
echo Q14_DONE >> $R/q14_45/summary.md
