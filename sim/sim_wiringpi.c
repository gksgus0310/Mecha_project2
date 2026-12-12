/* sim/sim_wiringpi.c : virtual Raspberry Pi GPIO + two virtual DC motors (Pico HILS stand-in)
 *
 * Wiring (same as "실습 11"):
 *   motor1 (X): encoder A/B -> GPIO17/27, PWM GPIO19 (+) / GPIO26 (-)
 *   motor2 (Y): encoder A/B -> GPIO23/24, PWM GPIO20 (+) / GPIO21 (-)
 *   GPIO25 HIGH -> reset both motors (position, velocity = 0)
 *
 * Motor model (lecture slide):  (RJ)/(kt ke + R b) * w' + w = kt/(kt ke + R b) * V,  V = duty/100 * 12 V
 *   default: b 7.5e-4, ke = kt 0.28, R 6.0, J1 3.1e-4, J2 4.34e-4  -> max 6.45 rev/s, tau 22 / 31 ms
 * Override with environment variables to test other motors, e.g.
 *   SIM_J1=5e-4 SIM_J2=8e-4 SIM_B=1e-3 SIM_K=0.25 SIM_R=6 SIM_VSUP=12 ./XY_CONTROL ...
 *   SIM_B1 / SIM_B2, SIM_K1 / SIM_K2, SIM_R1 / SIM_R2   per-motor values (X, Y)
 *   SIM_ENC_FLIP1=1 / SIM_ENC_FLIP2=1  swap A/B of that encoder (tests the sign settings)
 *   SIM_REALTIME=1   run at wall-clock speed (the 1-minute auto tuner then makes as many runs as on the Pi)
 *   SIM_DEADBAND=3   duty [%] below which the motor gets no voltage (friction-like)
 *
 * Time is virtual: micros() advances the clock by SIM_DT_US each call and integrates the motors,
 * calling the registered encoder ISRs on every simulated edge, like the real interrupts.
 */
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <unistd.h>
#include "wiringPi.h"
#include "softPwm.h"

#define SIM_DT_US 10
#define EDGES_PER_REV 216
#define NPIN 64
#ifndef AXES
#define AXES 2
#endif
#if AXES == 3
#include "../xyz_pins.h"
#endif

typedef struct {
    int pinA, pinB, pwmPos, pwmNeg;
    double J, b, kt, ke, R;
    double theta, omega;     /* [rad], [rad/s] */
    long count;              /* edges actually emitted */
    int flip;
} Motor;

static Motor motor[AXES] = {
    {17, 27, 19, 26, 3.1e-4, 7.5e-4, 0.28, 0.28, 6.0, 0, 0, 0, 0},
    {23, 24, 20, 21, 4.34e-4, 7.5e-4, 0.28, 0.28, 6.0, 0, 0, 0, 0},
#if AXES == 3
    /* Practice motor: 4.50 mm/s and 150 ms at 12 V, 1 mm/rev. */
    {Z_ENC_A, Z_ENC_B, Z_PWM_POS, Z_PWM_NEG, 0.00297089227105, 0.00673928180699, 0.28, 0.28, 6.0, 0, 0, 0, 0},
#endif
};
static int level[NPIN];
static int duty[NPIN];
static void (*isr[NPIN])(void);
static unsigned long long vt_us = 0;   /* virtual time */
static double vsup = 12.0;
static double deadband = 0.0;
static int ready = 0;
static int realtime = 0;      /* SIM_REALTIME=1: run at wall-clock speed (e.g. for the 1-minute auto tuner) */

static double envd(const char *name, double def)
{
    const char *s = getenv(name);
    return s ? atof(s) : def;
}

static int quad_a(long c) { long s = ((c % 4) + 4) % 4; return s == 1 || s == 2; }
static int quad_b(long c) { long s = ((c % 4) + 4) % 4; return s == 2 || s == 3; }

static void set_enc_pins(Motor *m)
{
    int a = quad_a(m->count), b = quad_b(m->count);
    if (m->flip) { int t = a; a = b; b = t; }
    level[m->pinA] = a;
    level[m->pinB] = b;
}

static void emit_edge(Motor *m, int dir)
{
    int oldA = level[m->pinA], oldB = level[m->pinB];
    m->count += dir;
    set_enc_pins(m);
    if (level[m->pinA] != oldA && isr[m->pinA]) isr[m->pinA]();
    if (level[m->pinB] != oldB && isr[m->pinB]) isr[m->pinB]();
}

static void sim_init(void)
{
    if (ready) return;
    ready = 1;

    for (int i = 0; i < AXES; i++) {
        char name[24], nb[16], nk[16], nr[16];
        snprintf(name, sizeof name, "SIM_J%d", i + 1);
        motor[i].J = envd(name, motor[i].J);
        snprintf(name, sizeof name, "SIM_ENC_FLIP%d", i + 1);
        motor[i].flip = (int)envd(name, 0);
        snprintf(nb, sizeof nb, "SIM_B%d", i + 1); snprintf(nk, sizeof nk, "SIM_K%d", i + 1); snprintf(nr, sizeof nr, "SIM_R%d", i + 1);
        motor[i].b = envd(nb, envd("SIM_B", motor[i].b));
        motor[i].kt = motor[i].ke = envd(nk, envd("SIM_K", motor[i].kt));
        motor[i].R = envd(nr, envd("SIM_R", motor[i].R));
        set_enc_pins(&motor[i]);
    }
    vsup = envd("SIM_VSUP", 12.0);
    deadband = envd("SIM_DEADBAND", 0.0);
    realtime = (int)envd("SIM_REALTIME", 0);
    for (int i = 0; i < AXES; i++) {
        Motor *m = &motor[i];
        double den = m->kt * m->ke + m->R * m->b;
        fprintf(stderr, "[SIM] motor%d: max %.2f rev/s @%.0fV, tau %.1f ms%s\n", i + 1,
                m->kt / den * vsup / (2 * M_PI), vsup, m->R * m->J / den * 1000, m->flip ? ", encoder flipped" : "");
    }
}

static void sim_step(double dt)
{
    for (int i = 0; i < AXES; i++) {
        Motor *m = &motor[i];
        double d = duty[m->pwmPos] - duty[m->pwmNeg];
        double v = (fabs(d) <= deadband) ? 0.0 : d / 100.0 * vsup;
        double den = m->kt * m->ke + m->R * m->b;
        double tau = m->R * m->J / den;
        double wss = m->kt / den * v;
        m->omega += (wss - m->omega) * (1.0 - exp(-dt / tau));
        m->theta += m->omega * dt;
        long target = (long)floor(m->theta / (2 * M_PI) * EDGES_PER_REV);
        while (m->count < target) emit_edge(m, +1);
        while (m->count > target) emit_edge(m, -1);
    }
}

static void advance(unsigned long long us)
{
    sim_init();
    while (us > 0) {
        unsigned long long step = us < SIM_DT_US ? us : SIM_DT_US;
        vt_us += step;
        sim_step(step * 1e-6);
        if (realtime && vt_us % 1000 < step) usleep(1000);
        us -= step;
    }
}

int wiringPiSetupGpio(void) { sim_init(); return 0; }
void pinMode(int pin, int mode) { (void)pin; (void)mode; }
void pullUpDnControl(int pin, int pud) { (void)pin; (void)pud; }

void digitalWrite(int pin, int value)
{
    sim_init();
    if (pin < 0 || pin >= NPIN) return;
    if (pin == 25 && value == HIGH) {          /* HILS reset */
        for (int i = 0; i < AXES; i++) {
            motor[i].theta = motor[i].omega = 0;
            motor[i].count = 0;
            set_enc_pins(&motor[i]);
        }
    }
    level[pin] = value ? 1 : 0;
    duty[pin] = value ? 100 : 0;
}

int digitalRead(int pin) { return (pin >= 0 && pin < NPIN) ? level[pin] : 0; }

int wiringPiISR(int pin, int mode, void (*function)(void))
{
    (void)mode;
    if (pin >= 0 && pin < NPIN) isr[pin] = function;
    return 0;
}

unsigned int micros(void) { advance(SIM_DT_US); return (unsigned int)vt_us; }
unsigned int millis(void) { return (unsigned int)(vt_us / 1000); }
void delay(unsigned int ms) { advance((unsigned long long)ms * 1000); }
void delayMicroseconds(unsigned int us) { advance(us); }

int softPwmCreate(int pin, int value, int range)
{
    (void)range;
    if (pin >= 0 && pin < NPIN) duty[pin] = value;
    return 0;
}

void softPwmWrite(int pin, int value)
{
    if (value < 0) value = 0;
    if (value > 100) value = 100;
    if (pin >= 0 && pin < NPIN) duty[pin] = value;
}
