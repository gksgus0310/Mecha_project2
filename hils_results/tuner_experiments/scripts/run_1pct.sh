#!/bin/bash
# 1% 기준 튜닝 게인으로 1단계 2~7번 + 2단계 예시를 다시 실행 -> results_1pct/, 답안지 1단계_답안지_1퍼센트.docx
cd ~/mecha-project2
rm -rf results_1pct; mkdir -p results_1pct
cp gains.conf results_1pct/gains_orig.conf; trap 'cp results_1pct/gains_orig.conf gains.conf' EXIT
sed -e 's/^POS_X .*/POS_X           261.1  0      13.055/' -e 's/^POS_Y .*/POS_Y           227.62 22.762 0/' results_1pct/gains_orig.conf > gains_1pct.conf
cp gains_1pct.conf gains.conf
sed 's#OUT=results$#OUT=results_1pct#' run_all.sh > run_all_1pct.sh; chmod +x run_all_1pct.sh
./run_all_1pct.sh
cp gains_1pct.conf motor.txt results_1pct/
python3 make_answer.py results_1pct --gains gains_1pct.conf --out 1단계_답안지_1퍼센트.docx
echo ALLDONE
