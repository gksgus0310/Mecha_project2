#!/bin/bash
# 12/14 LearnUS 제출용 소스코드 zip 만들기 (Pi에서 실행: 현장에서 고친 코드 그대로 묶인다)
#   ./make_submission.sh                       소스코드만
#   ./make_submission.sh q1 q2 simple/q1 ...   2단계 결과 폴더도 함께 (2단계_결과/ 아래로 복사)
# 결과: ~/2조_소스코드_MMDD_HHMM.zip  (실행 파일, __pycache__ 제외)
set -e
cd "$(dirname "$0")"
NAME="2조_소스코드_$(date +%m%d_%H%M)"
TMP=$(mktemp -d)
D="$TMP/$NAME"
mkdir -p "$D"

FILES="README_제출.md
AUTO_CONTROL_PROJ.c AUTO_TUNE_PROJ.py AUTO_TUNE_T2.py AUTO_TUNE_T1.py EVALUATOR.py PROJECT_SCORE.py PLOT_GRAPH_PROJ.py
XY_CONTROL.c gains.conf motor.txt traj.py traj_dmax.py path_gui.py plot_xy.py ident.py run_all.sh Makefile make_answer.py
prep_pi.sh pid_compare.sh flash_pico.py batch_run.sh fr_tune.py fr_run.sh fr_match.sh fw_cmp.sh pi_flash.sh"
for f in $FILES; do
    if [ -f "$f" ]; then cp "$f" "$D/"; else echo "없음 (건너뜀): $f"; fi
done

# 소스 폴더: 코드와 설명만 (실행 파일, 실행 결과 제외)
mkdir -p "$D/simple" "$D/sim" "$D/traj"
cp simple/*.c simple/*.py simple/README.md "$D/simple/" 2>/dev/null || true
cp sim/*.c sim/*.h "$D/sim/" 2>/dev/null || true
cp traj/*.csv "$D/traj/" 2>/dev/null || true

# 2단계 결과 (인자로 준 폴더/파일)
for x in "$@"; do
    mkdir -p "$D/2단계_결과"
    cp -r "$x" "$D/2단계_결과/"
done
find "$D" -name '__pycache__' -prune -exec rm -rf {} +

OUT="$HOME/$NAME.zip"
# python zipfile: 한글 파일 이름에 UTF-8 표시를 넣어 윈도우 탐색기에서도 안 깨진다 (리눅스 zip은 안 넣음)
python3 - "$TMP" "$NAME" "$OUT" <<'PY'
import os, sys, zipfile
tmp, name, out = sys.argv[1:]
n = 0
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(os.path.join(tmp, name)):
        dirs.sort()
        for f in sorted(files):
            full = os.path.join(root, f)
            z.write(full, os.path.relpath(full, tmp))
            n += 1
print("==", out)
print("파일 수:", n)
PY
[ -d "$TMP" ] && [ "$TMP" != "/" ] && rm -rf "$TMP"
