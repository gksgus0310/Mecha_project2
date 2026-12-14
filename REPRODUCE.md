# 같은 조건으로 재현하기

`RESULTS.md`의 숫자를 다시 얻는 데 필요한 장비, 소프트웨어 버전, 펌웨어, 명령을 모두 적었어요.
측정은 2026-12-12 새벽에 했어요.

## 1. 장비와 배선

| 항목 | 사용한 것 |
| --- | --- |
| 제어기 | Raspberry Pi 4 Model B Rev 1.5 (호스트 이름 `raspberrypi02`) |
| 가상 모터 | Raspberry Pi Pico (RP2040, UF2 Bootloader v3.0), HILS 펌웨어 |
| Pico 전원 | 노트북 USB (같은 선으로 펌웨어 교체, 시리얼 COM5) |
| 네트워크 | 노트북 ↔ 라파 랜선 직결, `ssh pi@raspberrypi02.local` |
| 배선 | 실습 11과 동일. 모터1(X) 엔코더 A/B → GPIO 17/27, PWM → GPIO 19(+)/26(−). 모터2(Y) 엔코더 → 23/24, PWM → 20/21. Reset → GPIO 25. GND 공통 |

## 2. 라파 소프트웨어 (측정 당시 버전)

| 항목 | 버전 |
| --- | --- |
| OS | Debian GNU/Linux 13 (trixie), 커널 6.18.50+rpt-rpi-v8 |
| gcc | 14.2.0 (Debian 14.2.0-19) |
| wiringPi | 3.20 (`gpio -v`) |
| Python | 3.13.5, matplotlib 3.10.1, numpy 2.2.4, python-docx 1.2.0 |
| 글꼴 | fonts-nanum 20200506-1 (그래프 한글) |
| 엔코더 | 수업 배포 `encoder_fix` (`/usr/local/bin`). config.txt에 rotary-encoder 오버레이 2개(Simulink용)가 있어서, **부팅할 때마다 `sudo encoder_fix c`** |

```bash
sudo apt install -y python3-matplotlib fonts-nanum
pip install python-docx --break-system-packages
```

## 3. 펌웨어 (수업 배포 `HILS_firmware.zip`)

펌웨어는 수업 자료라서 이 레포에는 넣지 않았어요. LearnUS에서 받은 파일이 아래 해시와 같으면 같은 조건이에요.

| 파일 | SHA-256 |
| --- | --- |
| HILS_firmware.zip | `f4f7cf9153ddf727ed05abd2890a42323f89a005e692dd2a135f3d7d28ffc788` |
| Project_2axis.uf2 | `939f77a42ccbdb65061bd207ed3613620678a033d00eeda11d9337bb2544514b` |
| Practice1_2axis.uf2 | `6cc4951e6b46ec429c0a6b7f4b1783278038248adc7b1a38b789996aa439fa5c` |
| Practice2_2axis.uf2 | `8d452c1d35a212059686261d376ef8ee457cf6a05cc4f675139a0e57b3d02f82` |
| Practice3_2axis.uf2 | `8a273ec9d56a422494cc8ae116b303ee1d7a6d70044f24e8fa3fda61ef3bc41e` |

확인 방법: Windows `certutil -hashfile <파일> SHA256`, Linux `sha256sum <파일>`.
올리는 방법: BOOTSEL을 누른 채 USB 연결 → `RPI-RP2` 드라이브에 복사. Pico가 PC에 정상 모드로 꽂혀 있으면 버튼 없이 `python flash_pico.py --port COM5 --uf2 Project_2axis.uf2`로도 돼요.

## 4. 실행 순서 (측정 때와 같은 순서)

```bash
git clone https://github.com/gksgus0310/mecha_project2 && cd mecha_project2
# Pico에 Project_2axis.uf2
./prep_pi.sh                                  # encoder_fix c, 빌드, ident 50 % 2 s → FF·최고속도 (motor.txt)
make axis1 && python3 AUTO_TUNE_T2.py         # 1번 X축: 초기값 10 0 0, 1분 (최종 답: 개선 기준 2 %)
make axis2 && python3 AUTO_TUNE_T2.py         # 1번 Y축
# gains.conf: POS_X / POS_Y에 Final gains (최종 답: 261.1 0 13.055 / 227.62 0 0). 원본 AUTO_TUNE_PROJ.py(3 %)로는 261.1 0 0 / 227.62 0 0
# (12/14부터 코드에 피드포워드 없음)
./run_all.sh                                  # 2~7번 + 2단계 예시 → results/
python3 make_answer.py results --names "..."  # 답안지 docx
./ff_compare.sh                               # FF 전후 비교 → ff_test/
# Pico에 Practice1_2axis.uf2 → ./rehearse.sh practice1   (2, 3도 같은 방법) → rehearsal/
# 끝나면 Project_2axis.uf2로 되돌리기
```

- 자동 튜너는 측정 잡음에 따라 매번 조금 다른 게인을 낼 수 있어요. 측정 때와 같은 게인으로 2~7번을 재현하려면 위 값을 `gains.conf`에 직접 넣으면 돼요 (`hils_results/step1/gains_used.conf`).
- `rehearse.sh`는 `gains.conf`의 P를 그대로 쓰고 FF만 새로 재요.
- `gains.conf`의 나머지 값 (측정 당시): VEL 20 200, VEL_WIN 5, D_ALPHA 0.2, SIGN 1 1.
- 궤적 기본값: vmax 4 mm/s, amax 20 mm/s² (`traj.py`), 제어주기 10 ms, 엔코더 216 edge/rev.

## 5. 라파 없이 (PC 시뮬레이션)

```bash
./run_all.sh sim                               # 강의 슬라이드 모터 모델, results_sim/
SIM_J1=6e-4 SIM_B1=2e-3 ./XY_CONTROL_SIM ident 50 2
```
Linux나 WSL의 gcc가 필요해요. 시뮬레이션 숫자는 HILS 실측과 다르고, 실측 답은 `hils_results/`에 있어요.
