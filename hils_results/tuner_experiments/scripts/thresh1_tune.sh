#!/bin/bash
# 1차 튜너: 시간 상한 BUDGET s + 개선/실패 기준 3% -> 1%. 나머지 로직은 원본 그대로
cd ~/mecha-project2
BUDGET=${BUDGET:-300}
OUT=results/thresh1_$(date +%Y%m%d_%H%M%S); mkdir -p $OUT
sed -e "s/<= 60.0:/<= float(os.environ.get('TUNE_BUDGET', '60')):/" -e 's/improvement_threshold = 0.03/improvement_threshold = 0.01/' -e '/reason/s/3%/1%/' AUTO_TUNE_PROJ.py > AUTO_TUNE_T1.py
diff AUTO_TUNE_PROJ.py AUTO_TUNE_T1.py > $OUT/diff.txt
cp motor.txt $OUT/motor_keep.txt
for ax in 1 2; do
  make axis$ax > /dev/null; mkdir -p $OUT/axis$ax
  echo "== axis$ax start $(date +%T)" >> $OUT/status.txt
  TUNE_BUDGET=$BUDGET python3 AUTO_TUNE_T1.py > $OUT/axis$ax/tune.log 2>&1
  echo "== axis$ax end $(date +%T) rc=$?" >> $OUT/status.txt
  mv results/*.csv $OUT/axis$ax/ 2>/dev/null; mv ./*.csv $OUT/axis$ax/ 2>/dev/null; mv TUNE_*.html $OUT/axis$ax/ 2>/dev/null
done
cp $OUT/motor_keep.txt motor.txt; echo DONE >> $OUT/status.txt
