#!/bin/bash
# 평가 펌웨어 준비: ident -> 2 % 튜너(답) -> gains.conf -> 3 % 튜너(비교)
cd ~/mecha-project2
R=results_eval; rm -rf $R; mkdir -p $R
cp gains.conf $R/gains_before.conf; cp motor.txt $R/motor_before.txt
sudo encoder_fix c > $R/encoder_fix.log 2>&1
make -s pi
f=$(sudo ./XY_CONTROL ident 50 3 | tail -1 | awk '{print $NF}'); mv "$f" $R/; python3 ident.py "$R/$f" > $R/ident.txt 2>&1
echo IDENT_DONE >> $R/status.txt
for th in 2 3; do
  T=AUTO_TUNE_T2.py; [ $th = 3 ] && T=AUTO_TUNE_PROJ.py
  for ax in 1 2; do
    make -s axis$ax > /dev/null; mkdir -p $R/t$th/axis$ax
    python3 $T > $R/t$th/axis$ax/tune.log 2>&1
    mv results/tuning_*.csv ./*_P*_I*_D*.csv TUNE_*.html $R/t$th/axis$ax/ 2>/dev/null
  done
  gx=$(grep 'Final gains' $R/t$th/axis1/tune.log | tr -d '[],' | awk '{print $3" "$4" "$5}')
  gy=$(grep 'Final gains' $R/t$th/axis2/tune.log | tr -d '[],' | awk '{print $3" "$4" "$5}')
  echo "t$th X $gx / Y $gy" | tee -a $R/gains.txt
  if [ $th = 2 ] && [ -n "$gx" ] && [ -n "$gy" ]; then
    sed -e "s/^POS_X .*/POS_X           $gx/" -e "s/^POS_Y .*/POS_Y           $gy/" -e 's/^#   1단계 답:.*/#   평가 펌웨어(Eval_2axis): 1차 튜너 개선 기준 2 % 결과 (1단계 답은 X 261.1 0 13.055 \\/ Y 227.62 0 0)/' $R/gains_before.conf > gains.conf
    echo GAINS_SET >> $R/status.txt
  fi
done
make -s pi; echo EVAL_PREP_DONE >> $R/status.txt
