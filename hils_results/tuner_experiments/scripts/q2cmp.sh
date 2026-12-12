#!/bin/bash
# Q2(10 mm 동시 스텝) 비교: 3% 게인 vs 1% 게인, 각 3회. gains.conf는 끝나면 원래대로 복구
cd ~/mecha-project2
OUT=results/q2cmp_$(date +%Y%m%d_%H%M%S); mkdir -p $OUT/g3 $OUT/g1
cp gains.conf $OUT/gains_orig.conf; trap 'cp $OUT/gains_orig.conf gains.conf' EXIT
make pi > /dev/null
setg(){ sed -e "s/^POS_X .*/POS_X           $1/" -e "s/^POS_Y .*/POS_Y           $2/" $OUT/gains_orig.conf > gains.conf; }
for rep in 1 2 3; do
  setg '261.1  0 0' '227.62 0 0'; f=$(sudo ./XY_CONTROL pos traj/step_10_10.csv 1 | tail -1 | awk '{print $NF}'); mv "$f" $OUT/g3/
  setg '261.1  0 13.055' '227.62 22.762 0'; f=$(sudo ./XY_CONTROL pos traj/step_10_10.csv 1 | tail -1 | awk '{print $NF}'); mv "$f" $OUT/g1/
done
echo $OUT
