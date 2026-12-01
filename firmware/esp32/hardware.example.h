// Copy to hardware.local.h and replace every placeholder before setting confirmed.
#pragma once

inline constexpr rover::HardwareConfig hardware{
    false, "unconfigured", 115200, -1, -1, -1, false, true, false, // enable, interlock, capture; active levels
    0, 0, // motor PWM frequency and resolution
    {0, {}, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0}, // DriveLimits in protocol.h
    {{-1, -1, -1, -1, -1, false, false}, {-1, -1, -1, -1, -1, false, false}}, // MotorPins by channel
    {{0, 0}, {0, 0}, {0, 0}}, // physical servo bounds by channel
    {{-1, 0, 0, 0, 0}, {-1, 0, 0, 0, 0}, {-1, 0, 0, 0, 0}}, // ServoPins by channel
    {-1, 0, 0}, {-1, 0, 0}, {-1, 0, 0}, // voltage, current, distance
    0, 0, 0 // voltage limits and absolute current limit
};
