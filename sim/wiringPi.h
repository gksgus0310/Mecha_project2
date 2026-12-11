/* sim/wiringPi.h : PC simulation stand-in for wiringPi (no Raspberry Pi / Pico needed)
 * Build:  gcc -Isim -o XY_CONTROL XY_CONTROL.c sim/sim_wiringpi.c -lm
 * The same controller source runs here; GPIO pins are wired to two virtual DC motors
 * (lecture "실습 11" model: motor1 = X, motor2 = Y) with 216-edge quadrature encoders.
 * Time is virtual: a 30 s run finishes in well under a second.
 */
#ifndef SIM_WIRINGPI_H
#define SIM_WIRINGPI_H

#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define PWM_OUTPUT 2
#define PUD_OFF 0
#define PUD_DOWN 1
#define PUD_UP 2
#define INT_EDGE_FALLING 1
#define INT_EDGE_RISING 2
#define INT_EDGE_BOTH 3
#ifndef TRUE
#define TRUE 1
#define FALSE 0
#endif

int wiringPiSetupGpio(void);
void pinMode(int pin, int mode);
void pullUpDnControl(int pin, int pud);
void digitalWrite(int pin, int value);
int digitalRead(int pin);
int wiringPiISR(int pin, int mode, void (*function)(void));
unsigned int micros(void);
unsigned int millis(void);
void delay(unsigned int ms);
void delayMicroseconds(unsigned int us);

#endif
