#!/bin/bash
# X축만: 배선 재확인(ident) 후 시간제한 해제 튜닝. 같은 nolimit 폴더에 axis1_retry로 저장
cd ~/mecha-project2
BUDGET=${BUDGET:-1200}
OUT=$(ls -d results/nolimit_* | tail -1); R=$OUT/axis1_retry; mkdir -p $R
cp motor.txt $R/motor_keep.txt
make pi > /dev/null
f=$(sudo ./XY_CONTROL ident 50 3 | tail -1 | awk '{print $NF}'); mv "$f" $R/; python3 ident.py "$R/$f" > $R/ident.txt 2>&1
cp $R/motor_keep.txt motor.txt
if grep -q '^X: 움직이지' $R/ident.txt; then echo 'X STILL NOT MOVING' >> $OUT/status.txt; exit 1; fi
make axis1 > /dev/null
echo "== axis1_retry start $(date +%T)" >> $OUT/status.txt
TUNE_BUDGET=$BUDGET python3 AUTO_TUNE_NOLIMIT.py > $R/tune.log 2>&1
echo "== axis1_retry end $(date +%T) rc=$?" >> $OUT/status.txt
mv results/*.csv $R/ 2>/dev/null; mv ./*.csv $R/ 2>/dev/null; mv TUNE_*.html $R/ 2>/dev/null
echo DONE_X >> $OUT/status.txt
