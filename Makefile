# Pi (HILS)
pi: XY_CONTROL
XY_CONTROL: XY_CONTROL.c
	gcc -O2 -o XY_CONTROL XY_CONTROL.c -lwiringPi -lm
axis1:    # 1번 문제: 1차 자동 튜너로 모터1(X) 튜닝
	gcc -O2 -DAXIS=1 -o AUTO_CONTROL_PROJ AUTO_CONTROL_PROJ.c -lwiringPi
axis2:    # 1번 문제: 모터2(Y)
	gcc -O2 -DAXIS=2 -o AUTO_CONTROL_PROJ AUTO_CONTROL_PROJ.c -lwiringPi

# PC simulation (no Pi / Pico)
sim: XY_CONTROL_SIM
XY_CONTROL_SIM: XY_CONTROL.c sim/sim_wiringpi.c
	gcc -O2 -Isim -o XY_CONTROL_SIM XY_CONTROL.c sim/sim_wiringpi.c -lm
sim-axis1:
	gcc -O2 -Isim -DAXIS=1 -o AUTO_CONTROL_PROJ AUTO_CONTROL_PROJ.c sim/sim_wiringpi.c -lm
sim-axis2:
	gcc -O2 -Isim -DAXIS=2 -o AUTO_CONTROL_PROJ AUTO_CONTROL_PROJ.c sim/sim_wiringpi.c -lm

.PHONY: pi axis1 axis2 sim sim-axis1 sim-axis2
