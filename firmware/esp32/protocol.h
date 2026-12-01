#pragma once

#include <cstddef>
#include <cstdint>

namespace rover {
constexpr size_t frame_capacity = 256;
constexpr int max_motors = 4;
constexpr int joints = 3;
constexpr uint32_t link_timeout_ms = 200;
constexpr uint32_t motion_timeout_ms = 180;

struct Sample {
    float volts{}, percent{}, amps{}, distance{-1};
    int capture{-1};
    int32_t ticks[max_motors]{};
};

struct ServoLimits {
    float minimum, maximum;
};

struct DriveLimits {
    int count;
    int side[max_motors];
    float pwm, linear, angular, track, wheel_speed, accel, metres_per_tick;
    float kp, ki, kd;
    uint32_t stall_ms;
};

class IO {
public:
    virtual ~IO() = default;
    virtual bool ready() = 0;
    virtual uint32_t challenge() = 0;
    virtual Sample sample() = 0;
    virtual void enable(bool value) = 0;
    virtual void motors(const float* pwm) = 0;
    virtual void servo(int channel, float angle) = 0;
};

uint16_t crc(const char* bytes, size_t length);

// All methods run on the same bounded, watchdog-supervised firmware loop.
class Controller {
public:
    Controller(IO& io, const char* profile, const DriveLimits& drive, const ServoLimits* bounds);
    void tick(uint32_t now);
    bool accept(char* line, uint32_t now, char (&reply)[frame_capacity]);
    bool armed() const { return session_ != 0; }

private:
    void stop();
    void zero();
    bool dispatch(char** args, size_t count, uint32_t now, char* payload, size_t size);
    bool servo_values(char** args, size_t count, bool single);
    void velocity_tick(uint32_t now);

    IO& io_;
    const char* profile_;
    const DriveLimits& drive_;
    const ServoLimits* bounds_;
    uint32_t challenge_, session_{}, seq_{}, link_{}, motion_{}, control_{}, lease_{motion_timeout_ms};
    bool velocity_{};
    float targets_[max_motors]{}, speeds_[max_motors]{}, integrals_[max_motors]{}, errors_[max_motors]{};
    uint32_t stall_[max_motors]{};
    Sample previous_{};
};
}
