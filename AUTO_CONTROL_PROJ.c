/* AUTO_CONTROL_PROJ  (1차 프로젝트 그대로 + HILS 2축용 축 선택만 추가) */
/* Usage: sudo ./AUTO_CONTROL_PROJ <reference [rev]> <max time [s]> <encoder counts per rev> <P> <I> <D> */
/* Ex)    sudo ./AUTO_CONTROL_PROJ 10 6 216 10 0 0      (P)   */
/*        sudo ./AUTO_CONTROL_PROJ 10 6 216 10 1 0.5    (PID) */
/* Build: gcc -DAXIS=1 -o AUTO_CONTROL_PROJ AUTO_CONTROL_PROJ.c -lwiringPi   (모터1 = X축)      */
/*        gcc -DAXIS=2 -o AUTO_CONTROL_PROJ AUTO_CONTROL_PROJ.c -lwiringPi   (모터2 = Y축)      */
/*        -DENC_SWAP 를 더하면 엔코더 A/B를 바꿈 (+PWM에서 위치가 −로 가면 사용)            */
/* 시작할 때 Pico Reset(GPIO25)을 눌러 가상모터 위치·속도를 0으로 만들고, 다른 축 PWM은 LOW 유지 */

#include <stdio.h>
#include <stdlib.h>     // atof()
#include <string.h>
#include <signal.h>
#include <wiringPi.h>
#include <softPwm.h>
#include <time.h>
#include <unistd.h>     // geteuid(), fchown()



#define LOOPTIME 10  // Sampling Time [ms]
#ifndef AXIS
#define AXIS 1
#endif
#if AXIS == 1           // Pico motor 1 (X)
#define ENC_PIN_A 17
#define ENC_PIN_B 27
#define MOTOR1 19   // Motor DI 1 (+)
#define MOTOR2 26   // Motor DI 2 (-)
#define IDLE_PWM_A 20   // other axis PWM, kept LOW
#define IDLE_PWM_B 21
#elif AXIS == 2        // Pico motor 2 (Y)
#define ENC_PIN_A 23
#define ENC_PIN_B 24
#define MOTOR1 20
#define MOTOR2 21
#define IDLE_PWM_A 19
#define IDLE_PWM_B 26
#elif AXIS == 3
#include "xyz_pins.h"
#define ENC_PIN_A Z_ENC_A
#define ENC_PIN_B Z_ENC_B
#define MOTOR1 Z_PWM_POS
#define MOTOR2 Z_PWM_NEG
#define IDLE_PWM_A 19
#define IDLE_PWM_B 26
#else
#error AXIS must be 1, 2, or 3
#endif
#ifdef ENC_SWAP
#define ENCODERA ENC_PIN_B
#define ENCODERB ENC_PIN_A
#else
#define ENCODERA ENC_PIN_A // Hall Sensor A
#define ENCODERB ENC_PIN_B // Hall Sensor B
#endif
#define HILS_RESET 25   // Pico reset pin: HIGH pulse -> virtual motors position/velocity = 0

#define NUM_ROWS 1100   // Size of array (row)
#define NUM_COLUMNS 3   // Size of array (col): time, position, target
#define DAQ_TIME 10000  // Data logging for 10s (max time must be <= this)

#define SHOW_LOG FALSE   // Show position in terminal
#define AUTO_NAME TRUE  // Name CSV file with current date/time

int encA;
int encB;
int encoderPosition = 0;    // Position of Encoder [count]
float redGearPosition = 0;  // Position of Motor [rev]

// Set by arguments
float referencePosition = 0;    // [rev]
unsigned int maxTime = 0;       // Auto exit time [ms]
int encPerRev = 0;              // Encoder counts per 1 rev of output shaft
float pGain = 0;                // P gain
float iGain = 0;                // I gain (0 if not used)
float dGain = 0;                // D gain (0 if not used)

float errorPosition = 0;
float controlInput = 0;     // Output of controller (PWM duty)

unsigned int checkTime;         // [us]
unsigned int checkTimeBefore;   // [us]
unsigned int startTime;         // [us]

int dataIndex = 0;
float dataArray[NUM_ROWS][NUM_COLUMNS]; // 2D array (rows x cols)
FILE* file;
char name[80];          // File name without extension
char filename[100];     // CSV file name

void handle_sigint(int sig) {   // Ctrl+C or max time: stop motor, save CSV and exit
    softPwmWrite(MOTOR1, 0);
    softPwmWrite(MOTOR2, 0);

    fprintf(file, "P gain, I gain, D gain\n");                   // Gains of this run (first 2 rows)
    fprintf(file, "%g, %g, %g\n", pGain, iGain, dGain);
    fprintf(file, "Time (s), Position (rev), Target (rev)\n");   // Header (third row)
    for (int i = 0; i < dataIndex; i++)
    {
        fprintf(file, "%.4f, %.3f, %.3f\n", dataArray[i][0], dataArray[i][1], dataArray[i][2]);
    }
    fclose(file);
    printf("CSV file created: %s\n", filename);   // Last line: Python reads the file name

    delay(100);    // Wait for softPwm threads to set pins LOW before exit
    exit(0);
}

void updateDataArray()  // Save time [s], position [rev] and target [rev]
{
    if (dataIndex >= NUM_ROWS) return;
    if (checkTime - startTime > DAQ_TIME * 1000) return;

    dataArray[dataIndex][0] = (float)(checkTime - startTime) / 1000000.0;
    dataArray[dataIndex][1] = redGearPosition;
    dataArray[dataIndex][2] = referencePosition;
    dataIndex++;
}

void funcEncoderA()     // Interrupt: edge on encoder A
{
    encA = digitalRead(ENCODERA);
    encB = digitalRead(ENCODERB);
    if (encA == HIGH)   // Rising at A
    {
        if (encB == LOW) encoderPosition++;
        else encoderPosition--;
    }
    else                // Falling at A
    {
        if (encB == LOW) encoderPosition--;
        else encoderPosition++;
    }
    redGearPosition = (float)encoderPosition / encPerRev;
    errorPosition = referencePosition - redGearPosition;
}

void funcEncoderB()     // Interrupt: edge on encoder B
{
    encA = digitalRead(ENCODERA);
    encB = digitalRead(ENCODERB);
    if (encB == HIGH)   // Rising at B
    {
        if (encA == LOW) encoderPosition--;
        else encoderPosition++;
    }
    else                // Falling at B
    {
        if (encA == LOW) encoderPosition++;
        else encoderPosition--;
    }
    redGearPosition = (float)encoderPosition / encPerRev;
    errorPosition = referencePosition - redGearPosition;
}

/* ********************************** */
/* ****** REWRITE THIS SECTION ****** */
/* ********************************** */
#define PID_DT (LOOPTIME / 1000.0f)  // Fixed 10 ms control period, in seconds
#define PID_PWM_MAX 100.0f          // softPwmCreate uses a 0-100 duty range
#define PID_D_ALPHA 0.2f            // Smooth encoder steps over several samples

void positionControl(float error)   // Position controller for motor PWM
{
    static float integral = 0.0f;   // I term in PWM units
    static float previousPosition = 0.0f;
    static float filteredVelocity = 0.0f;
    static int initialized = 0;
    float position = redGearPosition;
    float velocity;
    float derivative;
    float increment;
    float candidate;
    float limited;
    int pwm;

    if (!initialized) {
        previousPosition = position; // No derivative kick at startup
        initialized = 1;
    }
    velocity = (position - previousPosition) / PID_DT;
    previousPosition = position;
    filteredVelocity += PID_D_ALPHA * (velocity - filteredVelocity);
    derivative = -dGain * filteredVelocity;  // Differentiate position, not target

    increment = iGain * error * PID_DT;
    candidate = pGain * error + integral + increment + derivative;
    // Do not integrate further into saturation; allow unwinding.
    if (!((candidate > PID_PWM_MAX && increment > 0.0f) ||
          (candidate < -PID_PWM_MAX && increment < 0.0f))) {
        integral += increment;
    }
    controlInput = pGain * error + integral + derivative;
    limited = controlInput;
    if (limited > PID_PWM_MAX) limited = PID_PWM_MAX;
    if (limited < -PID_PWM_MAX) limited = -PID_PWM_MAX;

    if (limited > 0) {              // Direction by sign (+: MOTOR1, -: MOTOR2)
        pwm = (int)limited;         // Match original P control: truncate
        softPwmWrite(MOTOR1, pwm);
        softPwmWrite(MOTOR2, 0);
    }
    else {
        pwm = (int)(-limited);
        softPwmWrite(MOTOR2, pwm);
        softPwmWrite(MOTOR1, 0);
    }
}


int main(int argc, char *argv[])
// argc is number of arguments (+1 for program name)
// argv is array of arguments (CHAR)
{
    if (argc != 7) {
        // Exception
        printf("Arguments must be 6\n");
        printf("First arg: reference position (rev)\n");
        printf("Second arg: max time (sec, <= %d)\n", DAQ_TIME / 1000);
        printf("Third arg: encoder counts per 1 rev\n");
        printf("Fourth ~ sixth arg: P gain, I gain, D gain (enter 0 if not used)\n");
        printf("Ex) %s 10 6 216 10 0 0      (P)\n", argv[0]);     // argv[0]: program name
        printf("    %s 10 6 216 10 1 0.5    (PID)\n", argv[0]);
        return 1;
    }

    referencePosition = atof(argv[1]);      // atof: char* -> float
    maxTime = atof(argv[2]) * 1000;         // [s] -> [ms]
    encPerRev = atoi(argv[3]);              // atoi: char* -> int
    pGain = atof(argv[4]);
    iGain = atof(argv[5]);
    dGain = atof(argv[6]);

    if (maxTime > DAQ_TIME) {
        printf("Max time must be <= %d sec\n", DAQ_TIME / 1000);
        return 1;
    }
    if (encPerRev <= 0) {
        printf("Encoder counts must be > 0\n");
        return 1;
    }
    printf("Reference: %.2f rev, Max time: %.2f s, Encoder: %d, Gain: P %g, I %g, D %g\n",
           referencePosition, maxTime / 1000.0, encPerRev, pGain, iGain, dGain);
    if (geteuid() != 0) printf("Warning: run with sudo, or encoder counts may be lost\n");

    if (AUTO_NAME) {    // Date_time + gains, ex) 20261101_204818_P10_I0.5_D0
        char timeText[20];
        time_t now = time(NULL);
        strftime(timeText, sizeof(timeText), "%Y%m%d_%H%M%S", localtime(&now));

        // %g prints numbers without extra zeros (10, 0.5)
#if AXIS == 3
        snprintf(name, sizeof name, "%s_Z_P%g_I%g_D%g", timeText, pGain, iGain, dGain);
#else
        sprintf(name, "%s_P%g_I%g_D%g", timeText, pGain, iGain, dGain);
#endif
    }
    else {
        printf("Enter the file name: ");
        scanf("%s", name);
    }
    sprintf(filename, "%s.csv", name);   // Add extension
    file = fopen(filename, "w+");
    if (getenv("SUDO_UID")) fchown(fileno(file), atoi(getenv("SUDO_UID")), atoi(getenv("SUDO_GID")));   // CSV owner: you, not root

    signal(SIGINT, handle_sigint);
    wiringPiSetupGpio();
    pinMode(ENCODERA, INPUT);
    pinMode(ENCODERB, INPUT);
    pullUpDnControl(ENCODERA, PUD_OFF);   // Internal pull OFF (external pull-up circuit)
    pullUpDnControl(ENCODERB, PUD_OFF);   // Internal pull OFF (external pull-up circuit)

    pinMode(IDLE_PWM_A, OUTPUT);    // Other axis: PWM LOW (no float)
    pinMode(IDLE_PWM_B, OUTPUT);
    digitalWrite(IDLE_PWM_A, LOW);
    digitalWrite(IDLE_PWM_B, LOW);
#if AXIS == 3
    pinMode(20, OUTPUT);
    pinMode(21, OUTPUT);
    digitalWrite(20, LOW);
    digitalWrite(21, LOW);
#endif
    pinMode(MOTOR1, OUTPUT);
    pinMode(MOTOR2, OUTPUT);
    digitalWrite(MOTOR1, LOW);
    digitalWrite(MOTOR2, LOW);
    delay(300);                     // Let the virtual motor stop
    pinMode(HILS_RESET, OUTPUT);    // Reset virtual motors (same as Simulink InitFcn)
    digitalWrite(HILS_RESET, HIGH);
    delay(20);
    digitalWrite(HILS_RESET, LOW);
    delay(20);

    softPwmCreate(MOTOR1, 0, 100);  // Create soft Pwm
    softPwmCreate(MOTOR2, 0, 100);  // Create soft Pwm

    // Call encoder functions on every edge of A and B
    wiringPiISR(ENCODERA, INT_EDGE_BOTH, funcEncoderA);
    wiringPiISR(ENCODERB, INT_EDGE_BOTH, funcEncoderB);

    errorPosition = referencePosition - redGearPosition;
    checkTimeBefore = micros();
    startTime = micros();
    
    while(1)
    {
        checkTime = micros();
        if (checkTime - checkTimeBefore >= LOOPTIME * 1000)  // Run every LOOPTIME
        {
            positionControl(errorPosition);
            {   // 폭주 방지 (2차 추가): |PWM| >= 40 % 인데 0.5 s 동안 엔코더 변화 0 → 정지
                static int lastCount = 0, stuck = 0;
                if ((controlInput >= 40 || controlInput <= -40) && encoderPosition == lastCount) stuck++;
                else stuck = 0;
                lastCount = encoderPosition;
                if (stuck >= 50) {
                    printf("STOP: encoder does not change. Pi in Simulink mode? -> sudo encoder_fix c\n");
                    raise(SIGINT);
                }
            }

            if (SHOW_LOG) {
                printf("gearPos: %f errorPos: %f\n", redGearPosition, errorPosition);
            }

            updateDataArray();

            checkTimeBefore += LOOPTIME * 1000;     // Keep fixed sampling period

            if (checkTime - startTime >= maxTime * 1000)  // Time over
            {
                raise(SIGINT);  // Call handle_sigint (stop motor, save CSV, exit)
            }
        }
    }
    return 0;
}
