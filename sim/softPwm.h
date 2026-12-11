/* sim/softPwm.h : PC simulation stand-in for wiringPi softPwm */
#ifndef SIM_SOFTPWM_H
#define SIM_SOFTPWM_H
int softPwmCreate(int pin, int value, int range);
void softPwmWrite(int pin, int value);
#endif
