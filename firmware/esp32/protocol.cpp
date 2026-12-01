#include "protocol.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>

namespace rover {
namespace {
constexpr uint32_t max_id = 2147483647U;
constexpr size_t max_fields = 13;

bool id(const char* field, uint32_t& value) {
    if (!*field || (*field == '0' && field[1])) return false;
    value = 0;
    for (; *field; ++field) {
        if (*field < '0' || *field > '9' || value > (max_id - (*field - '0')) / 10) return false;
        value = value * 10 + (*field - '0');
    }
    return true;
}

bool value(const char* field, float& result, float low, float high) {
    char* end;
    result = std::strtof(field, &end);
    return end != field && *end == '\0' && std::isfinite(result) && low <= result && result <= high;
}

bool same(const char* first, const char* second) { return std::strcmp(first, second) == 0; }

bool field_valid(const char* field) {
    const auto length = std::strlen(field);
    if (!length || length > 32) return false;
    for (; *field; ++field) {
        const char c = *field;
        if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9')
            || c == '_' || c == '-' || c == '.')) return false;
    }
    return true;
}
}

uint16_t crc(const char* bytes, size_t length) {
    uint16_t check = 0xffff;
    for (size_t i = 0; i < length; ++i) {
        check ^= static_cast<uint16_t>(static_cast<uint8_t>(bytes[i])) << 8;
        for (int bit = 0; bit < 8; ++bit) {
            check = (check & 0x8000) ? (check << 1) ^ 0x1021 : check << 1;
        }
    }
    return check;
}

Controller::Controller(IO& io, const char* profile, const DriveLimits& drive, const ServoLimits* bounds)
    : io_(io), profile_(profile), drive_(drive), bounds_(bounds), challenge_(io_.challenge()) {}

void Controller::zero() {
    velocity_ = false;
    for (int i = 0; i < max_motors; ++i) {
        targets_[i] = speeds_[i] = integrals_[i] = errors_[i] = 0;
        stall_[i] = 0;
    }
    io_.motors(speeds_);
}

void Controller::stop() {
    session_ = 0;
    io_.enable(false);
    zero();
}

void Controller::tick(uint32_t now) {
    if (!armed()) return;
    if (!io_.ready() || now - link_ >= link_timeout_ms) {
        stop();
    } else if (now - motion_ >= lease_) {
        zero();
    } else if (velocity_ && now - control_ >= 20) {
        velocity_tick(now);
    }
}

void Controller::velocity_tick(uint32_t now) {
    const auto current = io_.sample();
    const uint32_t elapsed = now - control_;
    const float dt = elapsed / 1000.f;
    float pwm[max_motors]{};
    for (int i = 0; i < drive_.count; ++i) {
        const auto wrapped = static_cast<uint32_t>(current.ticks[i]) - static_cast<uint32_t>(previous_.ticks[i]);
        const auto ticks = static_cast<int32_t>(wrapped);
        const float measured = ticks * drive_.metres_per_tick / dt;
        if (std::abs(measured) > 2.f * drive_.wheel_speed + 2.f * drive_.metres_per_tick / dt) {
            stop();
            return;
        }
        speeds_[i] += std::clamp(targets_[i] - speeds_[i], -drive_.accel*dt, drive_.accel*dt);
        if (std::abs(speeds_[i]) < 1e-5f) {
            errors_[i] = integrals_[i] = 0;
            stall_[i] = 0;
            continue;
        }
        const float error = speeds_[i] - measured;
        const float integral = integrals_[i] + error * dt;
        const float command = speeds_[i] / drive_.wheel_speed + drive_.kp*error + drive_.ki*integral
                              + drive_.kd*(error-errors_[i])/dt;
        errors_[i] = error;
        if (drive_.ki > 0 && (std::abs(command) <= drive_.pwm || command*error < 0)) {
            integrals_[i] = integral;
        }
        pwm[i] = std::clamp(command, -drive_.pwm, drive_.pwm);
        if (std::abs(speeds_[i]) > drive_.wheel_speed*.2f && std::abs(measured) < std::abs(speeds_[i])*.1f) {
            stall_[i] += elapsed;
            if (stall_[i] >= drive_.stall_ms) {
                stop();
                return;
            }
        } else {
            stall_[i] = 0;
        }
    }
    previous_ = current;
    control_ = now;
    io_.motors(pwm);
}

bool Controller::servo_values(char** args, size_t count, bool single) {
    if (count != (single ? 2U : static_cast<size_t>(joints))) return false;
    uint32_t index = 0;
    if (single && (!id(*args++, index) || index >= joints)) return false;
    const int n = single ? 1 : joints;
    float angles[joints]{};
    for (int i = 0; i < n; ++i) {
        if (!value(args[i], angles[i], bounds_[index+i].minimum, bounds_[index+i].maximum)) return false;
    }
    for (int i = 0; i < n; ++i) io_.servo(index+i, angles[i]);
    return true;
}

bool Controller::dispatch(char** args, size_t count, uint32_t now, char* payload, size_t size) {
    uint32_t session, seq;
    if (count < 4 || !same(args[0], "1") || !id(args[1], session) || !id(args[2], seq) || !seq) return false;
    const char* type = args[3];
    const size_t n = count - 4;
    args += 4;
    if (session == 0 && n == 0) {
        if (same(type, "STOP") || same(type, "EMERGENCY_STOP")) {
            stop();
            return true;
        }
        if (same(type, "GET_STATUS")) {
            std::snprintf(payload, size, "|%s|%d|%d|%lu", profile_, io_.ready(), armed(),
                          static_cast<unsigned long>(challenge_));
            return true;
        }
        if (same(type, "GET_TELEMETRY")) {
            const auto data = io_.sample();
            char distance[20], capture[3];
            if (data.distance < 0) std::strcpy(distance, "NA");
            else std::snprintf(distance, sizeof(distance), "%.3f", data.distance);
            if (data.capture < 0) std::strcpy(capture, "NA");
            else std::snprintf(capture, sizeof(capture), "%d", data.capture != 0);
            int end = std::snprintf(payload, size, "|%.3f|%.3f|%.3f|%s|%s|%d", data.volts,
                                    data.percent, data.amps, distance, capture, armed());
            for (int i = 0; i < drive_.count && end >= 0 && static_cast<size_t>(end) < size; ++i) {
                end += std::snprintf(payload + end, size - end, "|%ld", static_cast<long>(data.ticks[i]));
            }
            return end >= 0 && static_cast<size_t>(end) < size;
        }
    }
    uint32_t challenge;
    if (same(type, "ARM") && session && !armed() && n == 1
        && id(args[0], challenge) && challenge == challenge_ && io_.ready()) {
        stop();
        session_ = session;
        seq_ = seq;
        const auto next = io_.challenge();
        challenge_ = next == challenge_ ? challenge_ % max_id + 1 : next;
        link_ = motion_ = now;
        lease_ = motion_timeout_ms;
        io_.enable(true);
        return true;
    }
    if (!session || session != session_ || seq <= seq_) return false;
    seq_ = seq;
    if (same(type, "HEARTBEAT") && n == 0) {
        // The link heartbeat deliberately cannot renew the motor lease.
    } else if (same(type, "SET_MOTOR_SPEED") && (n == static_cast<size_t>(drive_.count)
                                                || n == static_cast<size_t>(drive_.count + 1))) {
        uint32_t lease = motion_timeout_ms;
        if (n > static_cast<size_t>(drive_.count) &&
            (!id(args[drive_.count], lease) || lease == 0 || lease > motion_timeout_ms)) return false;
        float pwm[max_motors]{};
        for (int i = 0; i < drive_.count; ++i) {
            if (!value(args[i], pwm[i], -drive_.pwm, drive_.pwm)) return false;
        }
        if (velocity_) zero();
        io_.motors(pwm);
        lease_ = lease;
        motion_ = now;
    } else if (same(type, "SET_VELOCITY") && n == 2) {
        float linear, angular;
        if (!value(args[0], linear, -1, 1) || !value(args[1], angular, -1, 1)) return false;
        if (!velocity_) {
            zero();
            velocity_ = true;
            control_ = now;
            previous_ = io_.sample();
        }
        float peak = drive_.wheel_speed;
        for (int i = 0; i < drive_.count; ++i) {
            targets_[i] = linear*drive_.linear + drive_.side[i]*angular*drive_.angular*drive_.track/2;
            peak = std::max(peak, std::abs(targets_[i]));
        }
        for (int i = 0; i < drive_.count; ++i) targets_[i] *= drive_.wheel_speed / peak;
        lease_ = motion_timeout_ms;
        motion_ = now;
    } else if (same(type, "SET_SERVO_ANGLE") || same(type, "SET_COLLECTOR_POSITION")) {
        if (!servo_values(args, n, same(type, "SET_SERVO_ANGLE"))) return false;
    } else {
        return false;
    }
    link_ = now;
    return true;
}

bool Controller::accept(char* line, uint32_t now, char (&reply)[frame_capacity]) {
    tick(now);
    const auto length = std::strlen(line);
    if (length >= frame_capacity || length < 12) return false;
    char* checksum = std::strrchr(line, '|');
    if (!checksum || std::strlen(checksum + 1) != 4) return false;
    char expected[5];
    std::snprintf(expected, sizeof(expected), "%04X", static_cast<unsigned>(crc(line, checksum - line)));
    if (!same(checksum+1, expected)) return false;
    *checksum = '\0';
    char* args[max_fields]{line};
    size_t count = 1;
    for (char* p = line; *p; ++p) {
        if (*p != '|') continue;
        *p = '\0';
        if (count == max_fields) return false;
        args[count++] = p + 1;
    }
    for (size_t i = 0; i < count; ++i) {
        if (!field_valid(args[i])) return false;
    }
    uint32_t session, seq;
    if (count < 4 || !id(args[1], session) || !id(args[2], seq) || !seq) return false;
    char payload[200]{};
    const bool ok = dispatch(args, count, now, payload, sizeof(payload));
    const int written = std::snprintf(reply, frame_capacity, "1|%lu|%lu|%s%s",
                                      static_cast<unsigned long>(session), static_cast<unsigned long>(seq),
                                      ok ? "ACK" : "ERR", ok ? payload : "|INVALID");
    if (written < 0 || static_cast<size_t>(written) >= frame_capacity - 6) return false;
    std::snprintf(reply + written, frame_capacity - written, "|%04X\n",
                  static_cast<unsigned>(crc(reply, written)));
    return true;
}
}
