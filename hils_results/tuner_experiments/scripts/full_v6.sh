#!/bin/bash
# 1단계 v6: Q1 = 1차 튜너 개선 기준 2 % 결과(results_t2) -> Q2~Q7 + 2단계 예시 -> 답안지 v6
set -e
cd ~/mecha-project2
R=results_v6; rm -rf $R; mkdir -p $R
cp gains.conf $R/gains_before.conf
cp -r results_t2/axis1 $R/Q1_autotune_axis1; cp -r results_t2/axis2 $R/Q1_autotune_axis2; cp results_t2/diff.txt $R/Q1_diff.txt
gx=$(grep 'Final gains' $R/Q1_autotune_axis1/tune.log | tr -d '[],' | awk '{print $3" "$4" "$5}')
gy=$(grep 'Final gains' $R/Q1_autotune_axis2/tune.log | tr -d '[],' | awk '{print $3" "$4" "$5}')
echo "tuned(2%) X: $gx / Y: $gy" | tee $R/gains_tuned.txt
sed -e "s/^POS_X .*/POS_X           $gx/" -e "s/^POS_Y .*/POS_Y           $gy/" -e 's/개선 기준 3 %/개선 기준 2 %/' $R/gains_before.conf > gains.conf
sed 's#OUT=results$#OUT=results_v6#' run_all.sh > run_all_v6.sh; chmod +x run_all_v6.sh
./run_all_v6.sh
cp gains.conf motor.txt $R/
python3 make_answer.py $R --out 1단계_답안지_v6.docx
echo ALLDONE
