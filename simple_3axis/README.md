# 현장용 XYZ 실행 순서

저장소 전체를 Pi로 복사합니다. 이 폴더의 프로그램은 상위 폴더의 제어·경로·분석 소스를 공유합니다.

1. `../xyz_pins.h`의 Z BCM 번호를 공식 펌웨어 배선에 맞추고, `xyz.c` 상단의 PID·FF·부호를 설정합니다.
2. `path.py` 상단의 `PATH`, `VMAX`, `AMAX`를 편집합니다.
3. 저장소 루트에서 `make simple3`를 실행한 뒤 아래 순서로 구동합니다.

```bash
cd simple_3axis
sudo encoder_fix c
sudo ./xyz ident 50 3
python3 plot.py ident
# 식별 값을 xyz.c에 적용하면 루트에서 make simple3 재실행
python3 path.py
sudo ./xyz
python3 plot.py
```

`./xyz`는 기본적으로 `traj.csv`를 읽고 `log.csv`를 씁니다. 실행마다 `log.csv`를 갱신하므로 결과를 보관할 때는 해당 경로와 로그를 함께 복사합니다. 시뮬레이션은 루트에서 `make sim-simple3` 후 이 폴더에서 `./xyz_sim`을 실행하십시오.

```python
PATH = [("L", 50, 50, 30), ("L", 0, 25, 50)]
PATH = [("A", 10, 0, 0, 360, "XZ")]
PATH = [("F", "10-10*cos(t)", "10*sin(t)", "5*t/(2*pi)", 0, 2*math.pi)]
```

필요한 곳에서 `("S",)`로 정지하거나 `("W", 1.5)`로 1.5초 대기할 수 있습니다. 결과는 `result_xyz.png`, `result_time.png`, `result_contour.png`, `result_contour.csv`에 저장됩니다.
