#!/bin/bash
# Pi에 HILS를 꽂고 가장 먼저 한 번 실행: 엔코더 C 모드 전환, 패키지, 빌드, 부호·모터 특성 측정
#   ./prep_pi.sh
# MATLAB 엔코더 패치를 한 Pi는 켤 때마다 Simulink 모드라 C 코드에서 엔코더가 0이 된다 → encoder_fix c
set -e
cd "$(dirname "$0")"

if command -v encoder_fix >/dev/null 2>&1; then
    echo "== encoder_fix: C 모드로 전환 (재부팅하면 다시 Simulink 모드)"
    encoder_fix check 2>&1 || true
    sudo encoder_fix c 2>&1 || true
else
    echo "== encoder_fix 없음 (MATLAB 패치를 안 한 Pi) → 그대로 진행"
fi

python3 -c "import matplotlib" 2>/dev/null || sudo apt install -y python3-matplotlib
python3 -c "import docx" 2>/dev/null || pip install python-docx --break-system-packages \
    || echo "python-docx 설치 실패: 답안지는 PC에서 make_answer.py로 만들 것"

make pi
echo "== 개환 50 % 3초: 부호, 최고속도, tau 확인"
f=$(sudo ./XY_CONTROL ident 50 3 | tee /dev/stderr | tail -1 | awk '{print $NF}')
mkdir -p results/ident && mv "$f" results/ident/
python3 ident.py "results/ident/$f"
echo
echo "부호가 반대면 gains.conf SIGN_X / SIGN_Y 첫 값을 -1로 바꾸고 ./prep_pi.sh 다시."
echo "다음: make axis1 && python3 AUTO_TUNE_PROJ.py  →  make axis2 && python3 AUTO_TUNE_PROJ.py  →  gains.conf POS_X/POS_Y 기입  →  ./run_all.sh"
