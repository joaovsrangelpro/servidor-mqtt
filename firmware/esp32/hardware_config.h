#pragma once
#include "protocol.h"

namespace rover {
struct MotorPins {
    int pwm, direction, direction_b, encoder_a, encoder_b;
    bool motor_inverted, encoder_inverted;
};
struct ServoPins {
    int pwm;
    int pulse_min_us, pulse_max_us;
    float initial, max_deg_s;
};
struct AnalogSensor {
    int pin;
    float scale_per_mv, offset;
};
struct HardwareConfig {
    bool confirmed;
    const char* profile;
    uint32_t baud;
    int enable, interlock, capture;
    bool enable_high, interlock_high, capture_high;
    uint32_t pwm_hz;
    uint8_t pwm_bits;
    DriveLimits drive;
    MotorPins motors[max_motors];
    ServoLimits servo_limits[joints];
    ServoPins servos[joints];
    AnalogSensor voltage, current, distance;
    float minimum_voltage, maximum_voltage, max_abs_amps;
};
}

#if __has_include("hardware.local.h")
#include "hardware.local.h"
#else
inline constexpr rover::HardwareConfig hardware{
    false, "unconfigured", 115200, -1, -1, -1, false, false, false, 0, 0,
    {}, {}, {}, {}, {-1, 0, 0}, {-1, 0, 0}, {-1, 0, 0}, 0, 0, 0
};
#endif
