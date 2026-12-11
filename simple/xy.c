/* xy.c : 2축 XY 테이블 위치제어 (현장용 간단 버전)
 *
 * 하는 일: traj.csv의 목표(10 ms 간격)를 따라 X(모터1), Y(모터2)를 PID + 피드포워드로 제어하고 log.csv에 기록.
 *
 *   gcc -O2 -o xy xy.c -lwiringPi -lm         (Pi)
 *   sudo ./xy                 → traj.csv 따라가기 → log.csv
 *   sudo ./xy ident 50        → 두 축에 50 % 개환 3초 (최고속도·tau 측정용) → log.csv
 *
 * 현장에서 고칠 곳: 아래 "게인" 숫자 (고친 뒤 gcc 다시)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <signal.h>
#include <wiringPi.h>
#include <softPwm.h>

/* ===== 게인 (현장에서 여기만 고치면 됨) ===== */
/*                     X(모터1)  Y(모터2)                                      */
float KP[2] = {261.1, 227.62};  /* 위치 P   [% / mm]                          */
float KI[2] = {0,     0};       /* 위치 I   [% / (mm s)]  궤적에는 0 권장      */
float KD[2] = {0,     0};       /* 위치 D   [% s / mm]                        */
float KV[2] = {0,     0};       /* 속도 FF  [% / (mm/s)]  = 100 / 최고속도     */
float KA[2] = {0,     0};       /* 가속 FF  [% / (mm/s^2)] = KV * tau          */

/* ===== 배선 (실습 11) ===== */
#define DT 0.01                 /* 제어주기 10 ms */
#define CPR 216.0               /* 엔코더 edge / rev, 피치 1 mm → 216 edge / mm */
int ENC_A[2] = {17, 23}, ENC_B[2] = {27, 24};
int PWM_P[2] = {19, 20}, PWM_N[2] = {26, 21};
#define RESET_PIN 25

#define MAXN 12000              /* 최대 120 s */
float tr[MAXN][7];              /* t, xr, yr, vxr, vyr, axr, ayr */
float lg[MAXN][7];              /* t, xr, yr, x, y, ux, uy */
int ntr = 0, nlg = 0;
volatile long cnt[2];

/* 엔코더: A, B 변할 때마다 4체배 (1차 프로젝트와 같은 판정) */
void edge(int i, int isA) {
    int a = digitalRead(ENC_A[i]), b = digitalRead(ENC_B[i]);
    if (isA) cnt[i] += (a == b) ? -1 : 1;
    else     cnt[i] += (a == b) ? 1 : -1;
}
void xa(void) { edge(0, 1); }  void xb(void) { edge(0, 0); }
void ya(void) { edge(1, 1); }  void yb(void) { edge(1, 0); }

void pwm(int i, float u) {      /* u: -100 ~ 100 % */
    if (u > 100) u = 100;
    if (u < -100) u = -100;
    softPwmWrite(PWM_P[i], u > 0 ? (int)u : 0);
    softPwmWrite(PWM_N[i], u < 0 ? (int)-u : 0);
}

void finish(int sig) {          /* 정지 + log.csv 저장 */
    (void)sig;
    pwm(0, 0); pwm(1, 0);
    FILE *f = fopen("log.csv", "w");
    fprintf(f, "t,xr,yr,x,y,ux,uy\n");
    for (int k = 0; k < nlg; k++)
        fprintf(f, "%.2f,%.4f,%.4f,%.4f,%.4f,%.1f,%.1f\n", lg[k][0], lg[k][1], lg[k][2], lg[k][3], lg[k][4], lg[k][5], lg[k][6]);
    fclose(f);
    printf("saved log.csv (%d rows)\n", nlg);
    exit(0);
}

int main(int argc, char **argv) {
    int ident = argc > 1 && !strcmp(argv[1], "ident");
    float duty = ident && argc > 2 ? atof(argv[2]) : 50;
    float T;

    if (ident) T = 3.0;
    else {                      /* traj.csv 읽기 (첫 줄은 머리글) */
        FILE *f = fopen("traj.csv", "r");
        char line[256];
        if (!f) { printf("traj.csv 없음: python3 path.py 먼저\n"); return 1; }
        fgets(line, sizeof line, f);
        while (ntr < MAXN && fgets(line, sizeof line, f)) {
            float *r = tr[ntr];
            if (sscanf(line, "%f,%f,%f,%f,%f,%f,%f", &r[0], &r[1], &r[2], &r[3], &r[4], &r[5], &r[6]) == 7) ntr++;
        }
        fclose(f);
        T = tr[ntr - 1][0] + 1.0;   /* 끝난 뒤 1초 더 */
    }

    wiringPiSetupGpio();
    for (int i = 0; i < 2; i++) {
        pinMode(PWM_P[i], OUTPUT); pinMode(PWM_N[i], OUTPUT);
        digitalWrite(PWM_P[i], LOW); digitalWrite(PWM_N[i], LOW);
    }
    delay(300);                                         /* 가상모터 정지 대기 */
    pinMode(RESET_PIN, OUTPUT);                         /* Pico 리셋: 위치·속도 0 */
    digitalWrite(RESET_PIN, HIGH); delay(20); digitalWrite(RESET_PIN, LOW); delay(20);
    for (int i = 0; i < 2; i++) {
        softPwmCreate(PWM_P[i], 0, 100); softPwmCreate(PWM_N[i], 0, 100);
    }
    wiringPiISR(ENC_A[0], INT_EDGE_BOTH, xa); wiringPiISR(ENC_B[0], INT_EDGE_BOTH, xb);
    wiringPiISR(ENC_A[1], INT_EDGE_BOTH, ya); wiringPiISR(ENC_B[1], INT_EDGE_BOTH, yb);
    cnt[0] = cnt[1] = 0;
    signal(SIGINT, finish);     /* Ctrl+C 해도 저장 */

    float integ[2] = {0, 0}, prev[2] = {0, 0}, vel[2] = {0, 0};
    long stuck[2] = {0, 0}, last[2] = {0, 0};
    unsigned int t0 = micros();
    for (int k = 0; k * DT <= T && k < MAXN; k++) {
        while (micros() - t0 < (unsigned int)(k * DT * 1e6)) ;   /* 10 ms 맞추기 */
        int j = k < ntr ? k : ntr - 1;                            /* 궤적이 끝나면 마지막 점 유지 */
        float u[2], x[2];
        for (int i = 0; i < 2; i++) {
            x[i] = cnt[i] / CPR;                                  /* 위치 [mm] */
            vel[i] += 0.2 * ((x[i] - prev[i]) / DT - vel[i]);     /* 속도 (저역필터) */
            prev[i] = x[i];
            if (ident) { u[i] = duty; continue; }
            float ref = tr[j][1 + i];
            float vref = k < ntr ? tr[j][3 + i] : 0;
            float aref = k < ntr ? tr[j][5 + i] : 0;
            float e = ref - x[i];
            integ[i] += e * DT;
            u[i] = KP[i] * e + KI[i] * integ[i] + KD[i] * (vref - vel[i])   /* PID */
                 + KV[i] * vref + KA[i] * aref;                           /* 피드포워드 */
            if (u[i] > 100 || u[i] < -100) integ[i] -= e * DT;          /* 포화 중엔 적분 멈춤 */
        }
        pwm(0, u[0]); pwm(1, u[1]);
        for (int i = 0; i < 2; i++) {                             /* 안전: 40 % 이상 0.5 s인데 엔코더 0 → 정지 */
            stuck[i] = (fabsf(u[i]) >= 40 && cnt[i] == last[i]) ? stuck[i] + 1 : 0;
            last[i] = cnt[i];
            if (stuck[i] >= 50) { printf("STOP: 엔코더 안 변함 → sudo encoder_fix c\n"); finish(0); }
        }
        float row[7] = {k * DT, ident ? 0 : tr[j][1], ident ? 0 : tr[j][2], x[0], x[1], u[0], u[1]};
        memcpy(lg[nlg++], row, sizeof row);
    }
    finish(0);
}
