#!/bin/bash
# 1차 튜너, 개선 기준 3% -> 2% (시간 60 s 등 나머지는 원본 그대로). gains.conf는 안 바꿈
cd ~/mecha-project2
R=results_t2; rm -rf $R; mkdir -p $R
sed -e 's/improvement_threshold = 0.03/improvement_threshold = 0.02/' -e '/reason/s/3%/2%/' AUTO_TUNE_PROJ.py > AUTO_TUNE_T2.py
diff AUTO_TUNE_PROJ.py AUTO_TUNE_T2.py > $R/diff.txt
for ax in 1 2; do
  make axis$ax > /dev/null; mkdir -p $R/axis$ax
  python3 AUTO_TUNE_T2.py > $R/axis$ax/tune.log 2>&1
  mv results/tuning_*.csv ./*_P*_I*_D*.csv TUNE_*.html $R/axis$ax/ 2>/dev/null
done
echo T2_DONE >> $R/axis2/tune.log
