# XYZ 변경 내역

| 파일 | 변경 내용 |
|---|---|
| `XY_CONTROL.c` | 컴파일 시 축 수를 선택합니다. 3축에서 Z 인터럽트와 PWM, 부호, 속도 창, 공통 초기화 및 정지가 동작합니다. 위치 PID, 속도 PI, 포화·Anti-windup과 D항 필터 식은 그대로 적용합니다. XYZ 입력 헤더와 10 ms 샘플을 검증하고 XYZ 로그를 기록합니다. |
| `xyz_pins.h`, `gains_3axis.conf` | Z GPIO를 한 곳에서 설정합니다. X/Y의 기존 설정과 연습용 Z 설정을 XYZ 게인 파일에 둡니다. |
| `AUTO_CONTROL_PROJ.c`, `AUTO_TUNE_PROJ.py` | Z 전용 실행파일과 X/Y 유휴 LOW 출력을 추가했습니다. 환경변수로 Z 프로그램과 튜닝 시간 예산을 선택합니다. 초기값·탐색·평가식·실패 후보 처리와 기존 2축 60초 예산을 유지합니다. |
| `traj.py`, `traj_3axis.py` | XYZ 요청을 분기하여 3차원 선분과 평면 원호, 나선, 수식 곡선을 처리합니다. 기존 사다리꼴 프로파일을 사용하고 접선·곡률 벡터로 속도와 가속도를 투영합니다. |
| `plot_xy.py`, `plot_3axis.py` | 선분 투영 기반 윤곽오차 계산을 공용화하고 XYZ 로그와 그래프를 추가했습니다. |
| `ident.py`, `ident_3axis.py` | 기존 후반부 위치 직선 근사를 세 축에 적용하고 `motor_3axis.txt`를 생성합니다. |
| `sim/sim_wiringpi.c` | 기존 DC 모터 모델을 Z에 적용하고 GPIO·Reset·시뮬레이션 환경변수를 확장했습니다. |
| `simple_3axis/` | 현장용 `traj.csv` → `log.csv` → 플롯 흐름을 추가했습니다. 전체 버전과 제어·경로·분석 함수를 공유합니다. |
| `Makefile`, `.gitignore` | XYZ 빌드 대상과 생성물 경로를 추가했습니다. |

기존 `gains.conf`, `simple/`, `hils_results/`, 2축 스크립트와 펌웨어 원본은 보존했습니다.
