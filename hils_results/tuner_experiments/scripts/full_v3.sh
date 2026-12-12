#!/bin/bash
# 1단계 전체를 처음부터 다시: Q1 원본 튜너(60 s, 3%) -> gains.conf -> Q2~Q7 + 2단계 예시 -> 답안지 v3
set -e
cd ~/mecha-project2
R=results_v3; rm -rf $R; mkdir -p $R
cp gains.conf $R/gains_before.conf
sudo encoder_fix c > $R/encoder_fix.log 2>&1 || true
for ax in 1 2; do
  make axis$ax > /dev/null; mkdir -p $R/Q1_autotune_axis$ax
  python3 AUTO_TUNE_PROJ.py > $R/Q1_autotune_axis$ax/tune.log 2>&1
  mv results/tuning_*.csv ./*_P*_I*_D*.csv TUNE_*.html $R/Q1_autotune_axis$ax/ 2>/dev/null || true
done
gx=$(grep 'Final gains' $R/Q1_autotune_axis1/tune.log | tr -d '[],' | awk '{print $3" "$4" "$5}')
gy=$(grep 'Final gains' $R/Q1_autotune_axis2/tune.log | tr -d '[],' | awk '{print $3" "$4" "$5}')
echo "tuned X: $gx / Y: $gy" | tee $R/gains_tuned.txt
[ -n "$gx" ] && [ -n "$gy" ]
sed -e "s/^POS_X .*/POS_X           $gx/" -e "s/^POS_Y .*/POS_Y           $gy/" $R/gains_before.conf > gains.conf
sed 's#OUT=results$#OUT=results_v3#' run_all.sh > run_all_v3.sh; chmod +x run_all_v3.sh
./run_all_v3.sh
cp gains.conf motor.txt $R/
python3 make_answer.py $R --out 1단계_답안지_v3.docx
echo ALLDONE
