/* XY_CONTROL : 2축 이송계(X = Pico 모터1, Y = Pico 모터2) 제어기, 제어주기 10 ms
 *
 * Usage:
 *   sudo ./XY_CONTROL pos  <traj.csv> [추가시간 s]   위치제어: 궤적 파일의 xr, yr을 10 ms마다 목표로 갱신
 *   sudo ./XY_CONTROL vel  <traj.csv> [추가시간 s]   속도제어: 궤적 파일의 vxr, vyr을 목표 속도로 사용
 *   sudo ./XY_CONTROL ident <duty %> <시간 s>          개환(open-loop): 두 축에 같은 duty → 부호·최고속도·tau 확인
 *
 * 궤적 파일은 traj.py가 만든다 (열: t, xr, yr, vxr, vyr, axr, ayr; 단위 mm = rev, 피치 1 mm).
 * 게인·부호는 gains.conf에서 읽는다 (재컴파일 없이 현장에서 수정).
 * 결과: <날짜_시간>_<mode>_<궤적이름>.csv, 마지막 줄에 파일 이름 출력.
 *
 * Build (Pi):  gcc -O2 -o XY_CONTROL XY_CONTROL.c -lwiringPi -lm
 * Build (PC 시뮬레이션, 라파/피코 없이):  gcc -O2 -Isim -o XY_CONTROL_SIM XY_CONTROL.c sim/sim_wiringpi.c -lm
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <signal.h>
#include <time.h>
#include <unistd.h>
#include <wiringPi.h>
#include <softPwm.h>

#define LOOPTIME 10                 /* [ms] */
#define DT (LOOPTIME / 1000.0f)
#define ENC_PER_REV 216
#define PWM_MAX 100.0f
#define MAX_ROWS 12001              /* 120 s */
#define HILS_RESET 25

/* ---------- pins (실습 11 배선) ---------- */
typedef struct {
    int encA, encB, pwmPos, pwmNeg;
    volatile long count;
    int encSign, pwmSign;
} AxisHw;

static AxisHw hw[2] = {
    {17, 27, 19, 26, 0, 1, 1},      /* X: motor 1 */
    {23, 24, 20, 21, 0, 1, 1},      /* Y: motor 2 */
};

/* ---------- gains (gains.conf) ---------- */
typedef struct {
    float P, I, D;          /* position PID [%/mm], [%/(mm s)], [% s/mm] */
    float KV, KA;           /* feed-forward [%/(mm/s)], [%/(mm/s^2)] */
    float VP, VI;           /* velocity PI   [%/(mm/s)], [%/mm] */
    float integ, filtVel, prevPos;
    int init;
} Ctl;

static Ctl ctl[2] = {
    {200, 100, 4, 0, 0, 10, 100, 0, 0, 0, 0},
    {200, 100, 4, 0, 0, 10, 100, 0, 0, 0, 0},
};
static float dAlpha = 0.2f;         /* D-term velocity filter */
static int velWin = 5;              /* velocity = position difference over velWin samples */

/* ---------- trajectory / log ---------- */
static float (*traj)[7];            /* t, xr, yr, vxr, vyr, axr, ayr */
static int nTraj = 0;
static float (*logd)[11];           /* t, xr, yr, x, y, vxr, vyr, vx, vy, ux, uy */
static int nLog = 0;
static float posHist[2][64];
static char outName[160];
static char mode[16];
static FILE *outFile;
static long lastCount[2];
static int stuck[2];             /* 큰 출력인데 엔코더가 안 변한 샘플 수 */

/* ---------- encoder ISRs (1차 프로젝트와 같은 4체배 판정) ---------- */
static void encEdge(AxisHw *a, int changedIsA)
{
    int A = digitalRead(a->encA), B = digitalRead(a->encB);
    if (changedIsA) a->count += (A == HIGH) ? (B == LOW ? 1 : -1) : (B == LOW ? -1 : 1);
    else            a->count += (B == HIGH) ? (A == LOW ? -1 : 1) : (A == LOW ? 1 : -1);
}
static void isrXA(void) { encEdge(&hw[0], 1); }
static void isrXB(void) { encEdge(&hw[0], 0); }
static void isrYA(void) { encEdge(&hw[1], 1); }
static void isrYB(void) { encEdge(&hw[1], 0); }

static float axisPos(int i) { return hw[i].encSign * (float)hw[i].count / ENC_PER_REV; }

static void writePwm(int i, float u)
{
    int d;
    u *= hw[i].pwmSign;
    if (u > PWM_MAX) u = PWM_MAX;
    if (u < -PWM_MAX) u = -PWM_MAX;
    d = (int)fabsf(u);                  /* 1차와 같이 소수점 버림 */
    if (u > 0) { softPwmWrite(hw[i].pwmNeg, 0); softPwmWrite(hw[i].pwmPos, d); }
    else       { softPwmWrite(hw[i].pwmPos, 0); softPwmWrite(hw[i].pwmNeg, d); }
}

static void stopAll(void)
{
    for (int i = 0; i < 2; i++) { softPwmWrite(hw[i].pwmPos, 0); softPwmWrite(hw[i].pwmNeg, 0); }
}

/* ---------- controllers ---------- */
static float sat(float u) { return u > PWM_MAX ? PWM_MAX : (u < -PWM_MAX ? -PWM_MAX : u); }

/* 위치 PID + 속도/가속도 피드포워드.
 * D항은 (목표속도 - 측정속도): 고정 목표(step)에서는 1차와 같은 '측정값 미분', 움직이는 목표에서는 추종오차 미분 */
static float positionControl(Ctl *c, float pos, float ref, float vref, float aref)
{
    float err = ref - pos, vel, ff, inc, cand, u;
    if (!c->init) { c->prevPos = pos; c->init = 1; }
    vel = (pos - c->prevPos) / DT;
    c->prevPos = pos;
    c->filtVel += dAlpha * (vel - c->filtVel);
    ff = c->KV * vref + c->KA * aref;
    inc = c->I * err * DT;
    cand = c->P * err + c->integ + inc + c->D * (vref - c->filtVel) + ff;
    if (!((cand > PWM_MAX && inc > 0) || (cand < -PWM_MAX && inc < 0))) c->integ += inc;   /* anti-windup */
    u = c->P * err + c->integ + c->D * (vref - c->filtVel) + ff;
    return sat(u);
}

/* 속도 PI + 피드포워드. 측정속도 = velWin 샘플 위치차 (216 edge라 1샘플 차분은 0.46 rev/s 계단) */
static float velocityControl(Ctl *c, float vmeas, float vref)
{
    float err = vref - vmeas, inc = c->VI * err * DT;
    float cand = c->KV * vref + c->VP * err + c->integ + inc;
    if (!((cand > PWM_MAX && inc > 0) || (cand < -PWM_MAX && inc < 0))) c->integ += inc;
    return sat(c->KV * vref + c->VP * err + c->integ);
}

/* ---------- files ---------- */
static void loadGains(const char *path)
{
    FILE *f = fopen(path, "r");
    char line[256], key[32];
    float v[7];
    if (!f) { printf("Warning: %s not found, default gains used\n", path); return; }
    while (fgets(line, sizeof line, f)) {
        if (line[0] == '#' || line[0] == '\n') continue;
        int n = sscanf(line, "%31s %f %f %f %f %f %f %f", key, &v[0], &v[1], &v[2], &v[3], &v[4], &v[5], &v[6]);
        if (n < 2) continue;
        int ax = -1;
        if (strlen(key) >= 2 && (key[strlen(key) - 1] == 'X' || key[strlen(key) - 1] == 'Y'))
            ax = key[strlen(key) - 1] == 'X' ? 0 : 1;
        if (!strncmp(key, "POS_", 4) && ax >= 0 && n >= 4) { ctl[ax].P = v[0]; ctl[ax].I = v[1]; ctl[ax].D = v[2]; }
        else if (!strncmp(key, "FF_", 3) && ax >= 0 && n >= 3) { ctl[ax].KV = v[0]; ctl[ax].KA = v[1]; }
        else if (!strncmp(key, "VEL_", 4) && ax >= 0 && n >= 3) { ctl[ax].VP = v[0]; ctl[ax].VI = v[1]; }
        else if (!strncmp(key, "SIGN_", 5) && ax >= 0 && n >= 3) { hw[ax].encSign = v[0] < 0 ? -1 : 1; hw[ax].pwmSign = v[1] < 0 ? -1 : 1; }
        else if (!strcmp(key, "D_ALPHA")) dAlpha = v[0];
        else if (!strcmp(key, "VEL_WIN")) { velWin = (int)v[0]; if (velWin < 1) velWin = 1; if (velWin > 50) velWin = 50; }
    }
    fclose(f);
}

static int loadTraj(const char *path)
{
    FILE *f = fopen(path, "r");
    char line[512];
    if (!f) { printf("Cannot open %s\n", path); return 0; }
    while (fgets(line, sizeof line, f) && nTraj < MAX_ROWS) {
        float r[7] = {0};
        if (line[0] == '#' || (line[0] != '-' && line[0] != '.' && (line[0] < '0' || line[0] > '9'))) continue;
        int n = sscanf(line, "%f,%f,%f,%f,%f,%f,%f", &r[0], &r[1], &r[2], &r[3], &r[4], &r[5], &r[6]);
        if (n >= 3) { memcpy(traj[nTraj], r, sizeof r); nTraj++; }
    }
    fclose(f);
    return nTraj;
}

static void saveAndExit(int sig)
{
    (void)sig;
    stopAll();
    fprintf(outFile, "# mode %s, P/I/D X %g %g %g Y %g %g %g, FF X %g %g Y %g %g, VEL X %g %g Y %g %g, VEL_WIN %d\n",
            mode, ctl[0].P, ctl[0].I, ctl[0].D, ctl[1].P, ctl[1].I, ctl[1].D,
            ctl[0].KV, ctl[0].KA, ctl[1].KV, ctl[1].KA, ctl[0].VP, ctl[0].VI, ctl[1].VP, ctl[1].VI, velWin);
    fprintf(outFile, "t,xr,yr,x,y,vxr,vyr,vx,vy,ux,uy\n");
    for (int k = 0; k < nLog; k++) {
        float *d = logd[k];
        fprintf(outFile, "%.2f,%.4f,%.4f,%.4f,%.4f,%.3f,%.3f,%.3f,%.3f,%.1f,%.1f\n",
                d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[7], d[8], d[9], d[10]);
    }
    fclose(outFile);
    printf("CSV file created: %s\n", outName);
    delay(100);
    exit(0);
}

int main(int argc, char *argv[])
{
    float runTime, identDuty = 0;
    const char *tag;

    if (argc < 3 || (strcmp(argv[1], "pos") && strcmp(argv[1], "vel") && strcmp(argv[1], "ident"))) {
        printf("Usage: sudo %s pos|vel <traj.csv> [extra s]\n       sudo %s ident <duty %%> <time s>\n", argv[0], argv[0]);
        return 1;
    }
    strncpy(mode, argv[1], sizeof mode - 1);
    traj = calloc(MAX_ROWS, sizeof *traj);
    logd = calloc(MAX_ROWS, sizeof *logd);
    loadGains("gains.conf");

    if (!strcmp(mode, "ident")) {
        identDuty = atof(argv[2]);
        runTime = argc > 3 ? atof(argv[3]) : 2.0f;
        tag = argv[2];
    } else {
        if (!loadTraj(argv[2])) { printf("Empty trajectory\n"); return 1; }
        runTime = traj[nTraj - 1][0] + (argc > 3 ? atof(argv[3]) : 2.0f);
        tag = strrchr(argv[2], '/') ? strrchr(argv[2], '/') + 1 : argv[2];
    }
    if (runTime * 100 + 2 > MAX_ROWS) { printf("Run time must be <= %d s\n", (MAX_ROWS - 2) / 100); return 1; }

    {   /* output file name */
        char ts[20], base[80];
        time_t now = time(NULL);
        strftime(ts, sizeof ts, "%Y%m%d_%H%M%S", localtime(&now));
        strncpy(base, tag, sizeof base - 1); base[sizeof base - 1] = 0;
        char *dot = strstr(base, ".csv"); if (dot) *dot = 0;
        snprintf(outName, sizeof outName, "%s_%s_%s.csv", ts, mode, base);
        outFile = fopen(outName, "w");
        if (!outFile) { printf("Cannot write %s\n", outName); return 1; }
        if (getenv("SUDO_UID") && fchown(fileno(outFile), atoi(getenv("SUDO_UID")), atoi(getenv("SUDO_GID")))) printf("Warning: chown failed\n");
    }
    printf("Mode %s, run %.2f s | X P%g I%g D%g KV%g KA%g | Y P%g I%g D%g KV%g KA%g | sign X %d/%d Y %d/%d\n",
           mode, runTime, ctl[0].P, ctl[0].I, ctl[0].D, ctl[0].KV, ctl[0].KA,
           ctl[1].P, ctl[1].I, ctl[1].D, ctl[1].KV, ctl[1].KA,
           hw[0].encSign, hw[0].pwmSign, hw[1].encSign, hw[1].pwmSign);
    if (geteuid() != 0) printf("Warning: run with sudo, or encoder counts may be lost\n");

    signal(SIGINT, saveAndExit);
    wiringPiSetupGpio();
    for (int i = 0; i < 2; i++) {
        pinMode(hw[i].encA, INPUT); pinMode(hw[i].encB, INPUT);
        pullUpDnControl(hw[i].encA, PUD_OFF); pullUpDnControl(hw[i].encB, PUD_OFF);   /* 외부 3.3 V 풀업 */
        pinMode(hw[i].pwmPos, OUTPUT); pinMode(hw[i].pwmNeg, OUTPUT);
        digitalWrite(hw[i].pwmPos, LOW); digitalWrite(hw[i].pwmNeg, LOW);
    }
    delay(300);                                     /* 가상모터 정지 대기 */
    pinMode(HILS_RESET, OUTPUT);                    /* Simulink InitFcn과 같은 Reset 펄스 */
    digitalWrite(HILS_RESET, HIGH); delay(20); digitalWrite(HILS_RESET, LOW); delay(20);
    for (int i = 0; i < 2; i++) {
        softPwmCreate(hw[i].pwmPos, 0, 100);
        softPwmCreate(hw[i].pwmNeg, 0, 100);
    }
    wiringPiISR(hw[0].encA, INT_EDGE_BOTH, isrXA);
    wiringPiISR(hw[0].encB, INT_EDGE_BOTH, isrXB);
    wiringPiISR(hw[1].encA, INT_EDGE_BOTH, isrYA);
    wiringPiISR(hw[1].encB, INT_EDGE_BOTH, isrYB);
    hw[0].count = hw[1].count = 0;

    unsigned int start = micros(), last = start;
    int k = 0;
    while (1) {
        unsigned int now = micros();
        if (now - last < LOOPTIME * 1000) continue;
        last += LOOPTIME * 1000;

        float t = k * DT, pos[2], vmeas[2], u[2], ref[2] = {0, 0}, vref[2] = {0, 0}, aref[2] = {0, 0};
        int j = k < nTraj ? k : nTraj - 1;
        for (int i = 0; i < 2; i++) {
            pos[i] = axisPos(i);
            int w = k < velWin ? k : velWin;            /* 처음 몇 샘플은 있는 만큼만 */
            vmeas[i] = w > 0 ? (pos[i] - posHist[i][(k - w) % 64]) / (w * DT) : 0;
            posHist[i][k % 64] = pos[i];
        }
        if (nTraj > 0) {
            ref[0] = traj[j][1]; ref[1] = traj[j][2];
            if (k < nTraj) { vref[0] = traj[j][3]; vref[1] = traj[j][4]; aref[0] = traj[j][5]; aref[1] = traj[j][6]; }
        }
        for (int i = 0; i < 2; i++) {
            if (!strcmp(mode, "pos"))      u[i] = positionControl(&ctl[i], pos[i], ref[i], vref[i], aref[i]);
            else if (!strcmp(mode, "vel")) u[i] = velocityControl(&ctl[i], vmeas[i], vref[i]);
            else                           u[i] = identDuty;
            writePwm(i, u[i]);
        }
        for (int i = 0; i < 2; i++) {    /* 폭주 방지: |u| >= 40 % 인데 0.5 s 동안 엔코더 변화 0 → 정지 */
            if (fabsf(u[i]) >= 40.0f && hw[i].count == lastCount[i]) stuck[i]++;
            else stuck[i] = 0;
            lastCount[i] = hw[i].count;
            if (stuck[i] >= 50) {
                stopAll();
                printf("STOP: %c axis encoder does not change (PWM %.0f%%). Pi in Simulink mode? -> sudo encoder_fix c\n",
                       i ? 'Y' : 'X', u[i]);
                raise(SIGINT);
            }
        }
        if (nLog < MAX_ROWS) {
            float row[11] = {t, ref[0], ref[1], pos[0], pos[1], vref[0], vref[1], vmeas[0], vmeas[1], u[0], u[1]};
            memcpy(logd[nLog++], row, sizeof row);
        }
        k++;
        if (t >= runTime) raise(SIGINT);
    }
    return 0;
}
