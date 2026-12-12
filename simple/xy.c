/* =====================================================================================
 * xy.c : 2축 XY 테이블 위치제어 (현장용 간단 버전, 주석판)
 * =====================================================================================
 *
 * [이 프로그램이 하는 일]
 *   1) traj.csv(= path.py가 만든 목표)를 한 줄씩 읽는다. 한 줄 = 10 ms 한 칸의 목표.
 *   2) 10 ms마다 엔코더로 X, Y 현재 위치를 읽는다.
 *   3) 목표와 현재 위치의 차이(오차)로 PWM 출력을 계산한다 (PID + 피드포워드).
 *   4) PWM을 Pico(가상 모터)로 보낸다.
 *   5) 끝나면(또는 Ctrl+C) 기록을 log.csv로 저장한다 → plot.py가 그래프를 그린다.
 *
 * [실행]
 *   gcc -O2 -o xy xy.c -lwiringPi -lm     ← 게인을 고쳤으면 매번 다시 컴파일
 *   sudo ./xy                              ← traj.csv 따라가기 → log.csv
 *   sudo ./xy ident 50                     ← 개환(피드백 없이) 50 % 3초 → log.csv
 *                                             → python3 plot.py ident 로 최고속도, tau, KV, KA 확인
 *   (sudo가 필요한 이유: GPIO 인터럽트를 빠르게 받기 위해. 안 쓰면 엔코더 펄스를 놓칠 수 있음)
 *
 * [단위]
 *   위치 mm, 속도 mm/s, 가속도 mm/s^2. 피치 1 mm라서 1 mm = 모터 1바퀴 = 엔코더 216 edge.
 *   출력 u 는 PWM % (-100 ~ +100). +면 GPIO19(모터1)/20(모터2), -면 26/21 쪽 핀으로 나감.
 *
 * [자주 고칠 곳 바로가기]
 *   (A) 게인            → 바로 아래 "게인" 블록
 *   (B) 제어 식 바꾸기   → main() 안 "제어 식" 블록 (예: 교차결합, 다른 피드포워드)
 *   (C) 기록 항목 추가   → lg 배열 크기, finish()의 fprintf, main() 끝의 row[]  (세 곳 같이)
 * ===================================================================================== */
#include <stdio.h>      /* printf, fopen */
#include <stdlib.h>     /* atof, exit */
#include <string.h>     /* strcmp, memcpy */
#include <math.h>       /* fabsf */
#include <signal.h>     /* Ctrl+C 받기 */
#include <wiringPi.h>   /* GPIO, 인터럽트, micros() */
#include <softPwm.h>    /* 소프트웨어 PWM (아무 핀에나 PWM, 주기 10 ms = 100 Hz) */

/* =====================================================================================
 * (A) 게인 : 현장에서 제일 먼저 고칠 곳. 배열 [0] = X축(모터1), [1] = Y축(모터2)
 * ===================================================================================== */
float KP[2] = {261.1, 227.62};  /* 위치 P  [% / mm]
                                   오차 1 mm당 PWM 몇 %. 1차 자동 튜너로 구한 값.
                                   크면 빨리 따라가지만 너무 크면 떨림(10 ms 지연 때문).          */
float KI[2] = {0,     0};       /* 위치 I  [% / (mm·s)]
                                   오차가 쌓인 만큼 더 밀어줌. 고정 목표(step)의 남은 오차를 없앰.
                                   ※ 궤적에는 0 권장: 움직이는 동안 적분이 쌓였다가 멈출 때 넘침
                                     (실측: 직선 끝점 0.17 mm 지나침, 원이 0.2 mm 커짐).           */
float KD[2] = {0,     0};       /* 위치 D  [% · s / mm]
                                   (목표속도 − 실제속도)에 곱함. 오버슈트를 줄임.
                                   속도 측정이 거칠어서(10 ms에 1 count = 0.46 mm/s) 크게 못 올림. */
float KV[2] = {0,     0};       /* 속도 피드포워드 [% / (mm/s)]
                                   = 100 / 최고속도. 목표속도를 내는 데 필요한 PWM을 미리 더함.
                                   ident로 측정 → plot.py ident 출력의 KV를 그대로 복사.           */
float KA[2] = {0,     0};       /* 가속 피드포워드 [% / (mm/s^2)]
                                   = KV × tau. 가속·감속할 때 필요한 PWM을 미리 더함.
                                   ident 출력의 KA 복사. 0이어도 되지만 넣으면 출발·정지가 깔끔.    */
/* 예) ident 결과가 "X: KV 19.15, KA 1.90 / Y: KV 16.34, KA 0.98" 이면
 *     float KV[2] = {19.15, 16.34};  float KA[2] = {1.90, 0.98};  로 바꾸고 gcc 다시.      */

/* =====================================================================================
 * 배선과 고정값 (실습 11과 같음. 보통 안 고침)
 * ===================================================================================== */
#define DT 0.01                 /* 제어주기 10 ms (공지에서 고정)                              */
#define CPR 216.0               /* 엔코더 1바퀴 = 216 edge. 1바퀴 = 1 mm 이므로 216 edge/mm      */
int ENC_A[2] = {17, 23};        /* 엔코더 A상 핀: X(모터1) 17, Y(모터2) 23                       */
int ENC_B[2] = {27, 24};        /* 엔코더 B상 핀: X 27, Y 24                                     */
int PWM_P[2] = {19, 20};        /* + 방향 PWM 핀: X 19, Y 20                                     */
int PWM_N[2] = {26, 21};        /* − 방향 PWM 핀: X 26, Y 21                                     */
#define RESET_PIN 25            /* Pico 리셋: HIGH 펄스를 주면 가상모터 위치·속도가 0이 됨        */
/* 만약 +PWM을 줬는데 위치가 −로 간다면(ident에서 "부호 반대!"): 그 축의 ENC_A와 ENC_B를 서로 바꾼다. */

#define MAXN 12000              /* 최대 12000칸 = 120 s. 더 긴 경로면 늘리기                        */
float tr[MAXN][7];              /* 목표(traj.csv): t, xr, yr, vxr, vyr, axr, ayr                 */
float lg[MAXN][7];              /* 기록(log.csv) : t, xr, yr, x, y, ux, uy   ← (C) 항목 추가 시 7을 늘림 */
int ntr = 0, nlg = 0;           /* 목표 줄 수, 기록 줄 수                                         */
volatile long cnt[2];           /* 엔코더 카운트. 인터럽트가 바꾸므로 volatile                    */

/* =====================================================================================
 * 엔코더 인터럽트 : A 또는 B 신호가 바뀔 때마다(edge) 호출 → 4체배(1주기에 4 count)
 *   A가 바뀌었을 때 A == B 면 −1, 다르면 +1 / B가 바뀌었을 때는 반대.
 *   (1차 프로젝트의 if 문들을 한 줄로 줄인 것. 판정 결과는 같음)
 * ===================================================================================== */
void edge(int i, int isA) {
    int a = digitalRead(ENC_A[i]), b = digitalRead(ENC_B[i]);
    if (isA) cnt[i] += (a == b) ? -1 : 1;
    else     cnt[i] += (a == b) ? 1 : -1;
}
void xa(void) { edge(0, 1); }  void xb(void) { edge(0, 0); }   /* wiringPi는 인자 없는 함수만 받아서 */
void ya(void) { edge(1, 1); }  void yb(void) { edge(1, 0); }   /* 축·상마다 하나씩 만듦              */

/* =====================================================================================
 * PWM 출력 : u(−100~100 %)를 두 핀으로 나눠 보냄. 소수점은 버림(1차와 같음)
 * ===================================================================================== */
void pwm(int i, float u) {
    if (u > 100) u = 100;                       /* 포화: 12 V 이상은 못 냄              */
    if (u < -100) u = -100;
    softPwmWrite(PWM_P[i], u > 0 ? (int)u : 0); /* + 방향이면 P핀에 듀티, N핀은 0        */
    softPwmWrite(PWM_N[i], u < 0 ? (int)-u : 0);/* − 방향이면 반대                      */
}

/* =====================================================================================
 * 끝내기 : 모터 정지 + log.csv 저장. 정상 종료와 Ctrl+C 모두 여기로 옴
 * ===================================================================================== */
void finish(int sig) {
    (void)sig;
    pwm(0, 0); pwm(1, 0);                       /* 먼저 모터부터 멈춤 */
    FILE *f = fopen("log.csv", "w");
    fprintf(f, "t,xr,yr,x,y,ux,uy\n");         /* ← (C) 항목 추가 시 머리글에도 추가 */
    for (int k = 0; k < nlg; k++)
        fprintf(f, "%.2f,%.4f,%.4f,%.4f,%.4f,%.1f,%.1f\n",
                lg[k][0], lg[k][1], lg[k][2], lg[k][3], lg[k][4], lg[k][5], lg[k][6]);
    fclose(f);
    printf("saved log.csv (%d rows)\n", nlg);
    exit(0);
}

int main(int argc, char **argv) {
    /* ---------- 0. 실행 방식 결정 ---------- */
    int ident = argc > 1 && !strcmp(argv[1], "ident");   /* "./xy ident 50" 이면 개환 측정      */
    float duty = ident && argc > 2 ? atof(argv[2]) : 50; /* 개환 출력 %. 기본 50                */
    float T;                                             /* 전체 실행 시간 [s]                  */

    /* ---------- 1. 목표 읽기 ---------- */
    if (ident) T = 3.0;                                  /* 개환은 3초 (tau가 큰 모터도 정상상태 도달) */
    else {
        FILE *f = fopen("traj.csv", "r");
        char line[256];
        if (!f) { printf("traj.csv 없음: python3 path.py 먼저\n"); return 1; }
        if (!fgets(line, sizeof line, f)) return 1;      /* 첫 줄은 머리글이라 버림              */
        while (ntr < MAXN && fgets(line, sizeof line, f)) {
            float *r = tr[ntr];
            if (sscanf(line, "%f,%f,%f,%f,%f,%f,%f", &r[0], &r[1], &r[2], &r[3], &r[4], &r[5], &r[6]) == 7) ntr++;
        }
        fclose(f);
        T = tr[ntr - 1][0] + 1.0;                        /* 궤적이 끝난 뒤 1초 더 (정착 확인용)  */
    }

    /* ---------- 2. GPIO 준비 ---------- */
    wiringPiSetupGpio();                                 /* 핀 번호를 BCM(GPIO) 번호로 씀        */
    for (int i = 0; i < 2; i++) {                        /* PWM 핀을 먼저 LOW로: 부팅 직후 입력  */
        pinMode(PWM_P[i], OUTPUT); pinMode(PWM_N[i], OUTPUT);   /* 상태라 모터가 혼자 돌 수 있음 */
        digitalWrite(PWM_P[i], LOW); digitalWrite(PWM_N[i], LOW);
    }
    delay(300);                                          /* 가상모터가 완전히 멈출 때까지        */
    pinMode(RESET_PIN, OUTPUT);                          /* Pico 리셋 → 위치·속도 0에서 시작     */
    digitalWrite(RESET_PIN, HIGH); delay(20); digitalWrite(RESET_PIN, LOW); delay(20);
    for (int i = 0; i < 2; i++) {                        /* 소프트 PWM 시작 (범위 0~100)          */
        softPwmCreate(PWM_P[i], 0, 100); softPwmCreate(PWM_N[i], 0, 100);
    }
    wiringPiISR(ENC_A[0], INT_EDGE_BOTH, xa); wiringPiISR(ENC_B[0], INT_EDGE_BOTH, xb);  /* 엔코더 */
    wiringPiISR(ENC_A[1], INT_EDGE_BOTH, ya); wiringPiISR(ENC_B[1], INT_EDGE_BOTH, yb);  /* 인터럽트 */
    cnt[0] = cnt[1] = 0;                                 /* 리셋 후 카운트 0                      */
    signal(SIGINT, finish);                              /* Ctrl+C 눌러도 log.csv 저장            */

    /* ---------- 3. 제어 루프 (10 ms마다 한 번) ---------- */
    float integ[2] = {0, 0};                             /* I항 누적값 [PWM %] (1차와 같은 방식)    */
    float prev[2] = {0, 0}, vel[2] = {0, 0};             /* 속도 계산용: 이전 위치, 필터된 속도    */
    long stuck[2] = {0, 0}, last[2] = {0, 0};            /* 안전장치용                            */
    unsigned int t0 = micros();                          /* 시작 시각 [μs]                        */
    for (int k = 0; k * DT <= T && k < MAXN; k++) {      /* k = 칸 번호, 시각 = k × 10 ms         */
        while (micros() - t0 < (unsigned int)(k * DT * 1e6)) ;   /* k번째 칸 시각까지 기다림       */
        int j = k < ntr ? k : ntr - 1;                   /* 궤적이 끝나면 마지막 목표를 계속 유지  */
        float u[2], x[2];
        for (int i = 0; i < 2; i++) {                    /* i = 0: X축, 1: Y축                    */
            x[i] = cnt[i] / CPR;                         /* 현재 위치 [mm] = 카운트 / 216          */
            vel[i] += 0.2 * ((x[i] - prev[i]) / DT - vel[i]);   /* 속도 = 위치 차분을 저역필터로   */
            prev[i] = x[i];                                     /* 다듬은 값 (D항에만 씀)          */
            if (ident) { u[i] = duty; continue; }        /* 개환: 계산 없이 고정 출력              */

            float ref  = tr[j][1 + i];                   /* 목표 위치    (xr 또는 yr)              */
            float vref = k < ntr ? tr[j][3 + i] : 0;     /* 목표 속도    (끝난 뒤엔 0)             */
            float aref = k < ntr ? tr[j][5 + i] : 0;     /* 목표 가속도  (끝난 뒤엔 0)             */
            float e = ref - x[i];                        /* 위치 오차 [mm]                        */

            /* ===== (B) 제어 식 : 피드백(PID) + 피드포워드(FF) ===== */
            float pdf = KP[i] * e                        /* P : 오차에 비례                       */
                      + KD[i] * (vref - vel[i])          /* D : 속도 오차 (목표가 멈춰 있으면 −KD·속도) */
                      + KV[i] * vref                     /* FF: 목표 속도를 내는 데 필요한 출력     */
                      + KA[i] * aref;                    /* FF: 가속에 필요한 출력                 */
            /* I : 1차 프로젝트와 같은 조건부 적분 (anti-windup).
             *     이번 적분분 inc를 더했을 때 출력이 ±100 %를 넘는 방향이면 더하지 않고,
             *     포화에서 빠져나오는 방향이면 더한다. integ는 KI를 곱한 PWM % 단위.               */
            float inc = KI[i] * e * DT;
            float cand = pdf + integ[i] + inc;
            if (!((cand > 100 && inc > 0) || (cand < -100 && inc < 0))) integ[i] += inc;
            u[i] = pdf + integ[i];
            /* 다른 아이디어를 넣고 싶으면 여기에 항을 더한다. 예) 교차결합 (45° 직선용, 두 축 오차를 같게):
             *   float ec = (tr[j][1]-x[0]) - (tr[j][2]-x[1]);    X 오차가 더 크면 ec > 0
             *   u[i] += (i==0 ? 1 : -1) * KC * ec;                → X는 더 밀고 Y는 덜 밂  (KC는 위에 선언) */

        }
        pwm(0, u[0]); pwm(1, u[1]);                      /* 두 축 출력                            */

        for (int i = 0; i < 2; i++) {                    /* 안전장치: 40 % 이상 내는데 0.5 s(50칸) */
            stuck[i] = (fabsf(u[i]) >= 40 && cnt[i] == last[i]) ? stuck[i] + 1 : 0;  /* 동안 엔코더가 */
            last[i] = cnt[i];                                                        /* 그대로면     */
            if (stuck[i] >= 50) { printf("STOP: 엔코더 안 변함 → sudo encoder_fix c\n"); finish(0); }
        }                                                /* = 엔코더를 못 읽는 상태(Simulink 모드) */

        /* 기록 한 줄 : ← (C) 항목을 추가하려면 여기 row[]에 값을 넣고 lg 크기·finish()도 같이 */
        float row[7] = {k * DT, ident ? 0 : tr[j][1], ident ? 0 : tr[j][2], x[0], x[1], u[0], u[1]};
        memcpy(lg[nlg++], row, sizeof row);
    }
    finish(0);
}
