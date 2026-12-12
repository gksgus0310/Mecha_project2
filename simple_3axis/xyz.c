/* Field entry point: ./xyz reads traj.csv and writes log.csv. */
#define AXES 3
#define SIMPLE_XYZ

/* P, I, D, KV, KA, velocity P, velocity I; remaining entries are controller state. */
#define INITIAL_X_GAINS {261.1f, 0, 0, 0, 0, 20, 200, 0, 0, 0, 0}
#define INITIAL_Y_GAINS {227.62f, 0, 0, 0, 0, 20, 200, 0, 0, 0, 0}
#define INITIAL_Z_GAINS {250, 0, 0, 0, 0, 20, 200, 0, 0, 0, 0}
#define SIMPLE_X_ENC_SIGN 1
#define SIMPLE_Y_ENC_SIGN 1
#define SIMPLE_Z_ENC_SIGN 1
#define SIMPLE_X_PWM_SIGN 1
#define SIMPLE_Y_PWM_SIGN 1
#define SIMPLE_Z_PWM_SIGN 1

/* Edit the rehearsal Z GPIOs in ../xyz_pins.h. */
#include "../XY_CONTROL.c"
