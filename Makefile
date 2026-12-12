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

# XYZ uses the same controller and keeps separate executables and gains.
pi3: XYZ_CONTROL
XYZ_CONTROL: XY_CONTROL.c xyz_pins.h
	gcc $(CPPFLAGS) -O2 -DAXES=3 -o $@ XY_CONTROL.c -lwiringPi -lm
axis3: AUTO_CONTROL_PROJ_Z
AUTO_CONTROL_PROJ_Z: AUTO_CONTROL_PROJ.c xyz_pins.h
	gcc $(CPPFLAGS) -O2 -DAXIS=3 -o $@ AUTO_CONTROL_PROJ.c -lwiringPi

sim3: XYZ_CONTROL_SIM
XYZ_CONTROL_SIM: XY_CONTROL.c sim/sim_wiringpi.c sim/wiringPi.h sim/softPwm.h xyz_pins.h
	gcc $(CPPFLAGS) -O2 -DAXES=3 -Isim -o $@ XY_CONTROL.c sim/sim_wiringpi.c -lm
sim-axis3: AUTO_CONTROL_PROJ_Z_SIM
AUTO_CONTROL_PROJ_Z_SIM: AUTO_CONTROL_PROJ.c sim/sim_wiringpi.c sim/wiringPi.h sim/softPwm.h xyz_pins.h
	gcc $(CPPFLAGS) -O2 -DAXIS=3 -DAXES=3 -Isim -o $@ AUTO_CONTROL_PROJ.c sim/sim_wiringpi.c -lm

simple3: simple_3axis/xyz
simple_3axis/xyz: simple_3axis/xyz.c XY_CONTROL.c xyz_pins.h
	gcc $(CPPFLAGS) -O2 -o $@ simple_3axis/xyz.c -lwiringPi -lm
sim-simple3: simple_3axis/xyz_sim
simple_3axis/xyz_sim: simple_3axis/xyz.c XY_CONTROL.c sim/sim_wiringpi.c sim/wiringPi.h sim/softPwm.h xyz_pins.h
	gcc $(CPPFLAGS) -O2 -DAXES=3 -Isim -o $@ simple_3axis/xyz.c sim/sim_wiringpi.c -lm

.PHONY: pi axis1 axis2 sim sim-axis1 sim-axis2 pi3 axis3 sim3 sim-axis3 simple3 sim-simple3
