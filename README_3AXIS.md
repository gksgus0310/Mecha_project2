# XYZ 이송계 실행 매뉴얼

기존 10 ms 주기 위치 PID, 속도 PI, 속도·가속도 피드포워드, ADBI를 X/Y/Z에 독립 적용합니다. 이 문서의 3축 배선과 기본 Z 게인은 평가 전 연습용 가정입니다.

## 빌드와 실행

| 대상 | 기존 XY | XYZ |
|---|---|---|
| Raspberry Pi | `make pi` → `XY_CONTROL` | `make pi3` → `XYZ_CONTROL` |
| PC 시뮬레이터 | `make sim` → `XY_CONTROL_SIM` | `make sim3` → `XYZ_CONTROL_SIM` |
| 자동 튜너 | `make axis1` 또는 `make axis2` | `make axis3` → `AUTO_CONTROL_PROJ_Z` |
| 자동 튜너 시뮬레이터 | `make sim-axis1` 또는 `make sim-axis2` | `make sim-axis3` → `AUTO_CONTROL_PROJ_Z_SIM` |
| 현장용 XYZ |  | `make simple3` 또는 `make sim-simple3` |

위 빌드 명령은 Linux용입니다. Python 경로 생성과 분석에는 기존 NumPy, Matplotlib가 필요합니다. 튜닝 HTML은 기존 Plotly를 사용합니다.

```bash
# 기존 XY를 실행하는 명령
make sim
python3 traj.py line 0,0 50,50 --vmax 4 --amax 20
./XY_CONTROL_SIM pos traj/line_0-0_50-50.csv
./run_all.sh sim

# XYZ 시뮬레이션
make sim3
python3 traj.py line 0,0,0 50,50,30 --vmax 4 --amax 20 --name diag3
./XYZ_CONTROL_SIM pos traj_3axis/diag3.csv 2
python3 plot_xy.py <XYZ_결과.csv> --path traj_3axis/diag3_path.csv --out figs_3axis/diag3
```

제어기의 마지막 줄에 출력된 실제 CSV 파일명으로 `<XYZ_결과.csv>`를 바꾸십시오. `pos`와 `vel`의 마지막 인수는 궤적 종료 후 기록 시간입니다. `vel`은 궤적 끝에서 속도 지령을 0으로 내립니다. 지령 유지 구간만 기록하려면 추가 시간에 0을 지정하십시오.

## Raspberry Pi 4B와 Pico

1. 3축을 지원하는 평가용 Pico 펌웨어의 핀 배치와 공통 Reset 방식을 확인합니다. 차이가 있으면 `xyz_pins.h`의 Z BCM 설정을 맞춥니다. X/Y, GPIO25, Pi와 Pico 사이 신호는 [배선표](WIRING_3AXIS.md)를 참조합니다.
2. 강의 환경의 엔코더 모드를 `sudo encoder_fix c`로 설정하고 `make pi3`로 빌드합니다.
3. 저장소 루트에서 `sudo ./XYZ_CONTROL ident 50 3`을 실행하고 `python3 ident.py <ident_결과.csv>`로 세 축의 속도, 시정수, 엔코더 부호 및 FF를 계산합니다. `SIGN_Z`의 첫 값은 엔코더 부호, 둘째 값은 PWM 부호입니다. 입출력 방향을 확인한 뒤 폐루프를 실행합니다.
4. `gains_3axis.conf`의 `POS_*`, `FF_*`, `VEL_*`를 해당 축 실측값으로 조정합니다. `POS_Z 250 0 0`은 연습 시작값입니다. `FF_* 0 0`이면 FF를 끕니다.
5. 경로를 생성하고 `sudo ./XYZ_CONTROL pos traj_3axis/<이름>.csv`를 실행합니다. 속도 지령은 `vel` 모드로 실행합니다. 제어 로그와 목표 경로 파일을 한 폴더에 보관하면 `plot_xy.py --path`에서 경로 파일을 직접 지정할 수 있습니다.

`ident.py`가 만드는 `motor_3axis.txt`의 행 형식은 `축 최고속도(mm/s) 시정수(s)`입니다. 기본 자동 제한은 가장 낮은 최고속도와 가장 긴 시정수를 사용합니다. `--vmax`, `--amax`를 주면 지정값이 우선합니다. 식별 결과의 `KV = 100/vmax`, `KA = KV·tau`는 자동으로 게인 파일에 쓰지 않으므로 출력값을 확인한 뒤 반영합니다.

## Z축 PID 자동 튜닝

```bash
make axis3
TUNE_AXIS=3 TUNE_BUDGET=300 python3 AUTO_TUNE_PROJ.py
# Z 엔코더 A/B 보정이 필요해 확인한 경우
make -B axis3 CPPFLAGS=-DENC_SWAP
TUNE_AXIS=3 python3 AUTO_TUNE_PROJ.py 10 0 0

make sim-axis3
TUNE_AXIS=3 TUNE_SIM=1 SIM_REALTIME=1 python3 AUTO_TUNE_PROJ.py
```

`TUNE_AXIS=3`으로 Z 실행파일을 명시합니다. 기본 예산은 60초입니다. 단계별 게인 탐색, ITAE 평가, 오버슈트·정상오차 기준은 기존 튜너와 같습니다. 하드웨어 튜닝에서 X/Y PWM 핀은 LOW로 유지됩니다. 튜너의 Z 엔코더 A/B 선택은 빌드 옵션이며, `gains_3axis.conf`의 부호는 `XYZ_CONTROL` 실행에 적용됩니다. 튜닝 이력은 `results_3axis/`에 생성되며 최종 게인은 `POS_Z`에 직접 입력합니다.

## 경로 입력

```bash
python3 traj.py step 10 10 10 --time 3 --name xyz_step
python3 traj.py velstep 3 3 3 --time 3 --name xyz_vel
python3 traj.py trap 50 --axis z --name z_trap
python3 traj.py line 0,0,0 50,50,30 --vmax 4 --amax 20 --name diag3
python3 traj.py poly 0,0,0 50,50,30 0,25,50 --name poly3

python3 traj.py circle --start 0,0,0 --center 10,0,0 --plane XY --name xy_circle
python3 traj.py circle --start 0,0,0 --center 10,0,0 --plane XZ --name xz_circle
python3 traj.py circle --start 0,0,0 --center 0,10,0 --plane YZ --name yz_circle
python3 traj.py circle --start 0,0,0 --center 6,8,0 --plane 4,-3,5 --name tilted
python3 traj.py arc --start 0,0,0 --center 10,0,0 --plane XZ --sweep 90 --name xz_arc
python3 traj.py path --xyz "L20,0,0 A20,10,0,180,XY L0,20,0" --name stadium3
python3 traj.py helix --start 0,0,0 --center 10,0,0 --turns 1 --rise 5 --name helix3
python3 traj.py curve '10-10*cos(t)' '10*sin(t)' '5*t/(2*pi)' --name formula3
```

- XYZ 좌표는 `x,y,z`입니다. `circle`의 `--plane`은 `XY`, `XZ`, `YZ` 또는 법선벡터 `nx,ny,nz`입니다. 법선은 원 중심을 지나는 평면을 정의하며 시작점도 그 평면 위에 있어야 합니다. `--cw` 또는 음의 각도·회전수로 회전 방향을 바꿉니다.
- 경로 문자열에서 `Lx,y,z`는 직선, `Acx,cy,cz,deg[,plane]`은 원호, `Ccx,cy,cz[,turns[,plane]]`은 원, `S`는 정지, `W초`는 대기입니다. 평면 기본값은 XY입니다. `--xyz`는 XY와 인수가 겹치는 경로 문자열에서 XYZ 문법을 선택합니다.
- 매개변수 `t`는 곡선 변수입니다. 기본 범위는 `0~2π`이고 `--parameter-range 시작 끝`으로 설정합니다. 기본 산술과 `sin`, `cos`, `tan`, `sqrt`, `exp`, `log` 등 제한된 수학 함수가 지원됩니다. 곡선은 4,097점으로 호 길이와 도함수를 근사합니다. 끝점과 접선이 이어지는 구간은 연속 이동하고 접선 차가 1°를 넘으면 정지합니다. 요청 경로의 시작점이 원점 밖이면 먼저 직선으로 접근합니다.
- `--vmax`는 경로 방향 속도입니다. 축 지령은 이를 단위 접선으로 분배한 값입니다. `--amax`는 경로 방향 가속도이며 곡률에 의한 법선 가속도가 축별 값에 추가됩니다.

## 출력

| 파일 | 헤더 |
|---|---|
| `traj_3axis/<이름>.csv` | `t,xr,yr,zr,vxr,vyr,vzr,axr,ayr,azr` |
| `traj_3axis/<이름>_path.csv` | `x,y,z` |
| `<시각>_xyz_<모드>_<이름>.csv` | `t,xr,yr,zr,x,y,z,vxr,vyr,vzr,vx,vy,vz,ux,uy,uz` |

`plot_xy.py`는 XYZ 로그에 대해 3차원 경로, XY·XZ·YZ 투영, 각 축 위치·속도·PWM·추종오차 및 윤곽오차를 기록합니다. 점선은 지령, 실선은 실제 응답입니다. 위치제어의 윤곽오차는 전체 목표 경로 선분까지의 최단거리입니다. 경로 CSV가 없으면 로그의 목표 위치를 연결합니다. 속도제어 플롯은 속도 추종오차를 표시합니다.

시뮬레이터의 Z 기본 모델은 12 V에서 최고속도 4.50 mm/s, 시정수 0.150 s입니다. `SIM_J3`, `SIM_B3`, `SIM_K3`, `SIM_R3`, `SIM_ENC_FLIP3`으로 Z 모터를 바꿀 수 있습니다. 현장용 실행 순서는 [simple_3axis/README.md](simple_3axis/README.md), 검증 결과는 [TEST_RESULTS_3AXIS.md](TEST_RESULTS_3AXIS.md)에 있습니다.
