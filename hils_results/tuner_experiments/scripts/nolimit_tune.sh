#!/bin/bash
# 1차 튜너 시간제한 해제 실험: 60 s -> BUDGET s (안전 상한). 원본 AUTO_TUNE_PROJ.py는 그대로 둔다.
cd ~/mecha-project2
BUDGET=${BUDGET:-1200}
OUT=results/nolimit_$(date +%Y%m%d_%H%M%S); mkdir -p $OUT
sed "s/<= 60.0:/<= float(os.environ.get('TUNE_BUDGET', '60')):/" AUTO_TUNE_PROJ.py > AUTO_TUNE_NOLIMIT.py
diff AUTO_TUNE_PROJ.py AUTO_TUNE_NOLIMIT.py > $OUT/diff.txt
sudo encoder_fix c > $OUT/encoder_fix.log 2>&1
make pi > /dev/null
f=$(sudo ./XY_CONTROL ident 50 3 | tail -1 | awk '{print $NF}'); mv "$f" $OUT/; python3 ident.py "$OUT/$f" > $OUT/ident.txt 2>&1
cp motor.txt $OUT/motor_before.txt
for ax in 1 2; do
  make axis$ax > /dev/null
  mkdir -p $OUT/axis$ax
  echo "== axis$ax start $(date +%T)" >> $OUT/status.txt
  TUNE_BUDGET=$BUDGET python3 AUTO_TUNE_NOLIMIT.py > $OUT/axis$ax/tune.log 2>&1
  echo "== axis$ax end $(date +%T) rc=$?" >> $OUT/status.txt
  mv results/*.csv $OUT/axis$ax/ 2>/dev/null; mv ./*.csv $OUT/axis$ax/ 2>/dev/null; mv TUNE_*.html $OUT/axis$ax/ 2>/dev/null
done
cp $OUT/motor_before.txt motor.txt; echo DONE >> $OUT/status.txt
