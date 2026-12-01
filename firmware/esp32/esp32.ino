#include <Arduino.h>
#include <esp_system.h>
#include <freertos/FreeRTOS.h>
#include "hardware_config.h"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace {
class EspIO : public rover::IO {
public:
    bool begin();
    bool ready() override;
    uint32_t challenge() override { return esp_random() % 2147483647UL + 1; }
    rover::Sample sample() override;
    void enable(bool enabled) override;
    void motors(const float* pwm) override;
    void servo(int channel, float angle) override { target_[channel] = angle; }
    void service(uint32_t now);

private:
    struct Encoder {
        int a, b;
        bool inverted;
        volatile uint8_t previous{};
        volatile uint32_t ticks{};
    };

    static void ARDUINO_ISR_ATTR edge(void* context) {
        auto* encoder = static_cast<Encoder*>(context);
        const uint8_t next = (digitalRead(encoder->a) << 1) | digitalRead(encoder->b);
        const uint8_t previous = encoder->previous;
        encoder->previous = next;
        if (next == previous || (next ^ previous) == 3) return;
        const bool positive = ((previous >> 1) ^ (next & 1)) != 0;
        const uint32_t old = encoder->ticks;
        encoder->ticks = old + ((positive != encoder->inverted) ? 1U : UINT32_MAX);
    }

    bool valid_config();
    float read_analog(const rover::AnalogSensor& sensor) {
        return sensor.offset + sensor.scale_per_mv * analogReadMilliVolts(sensor.pin);
    }

    Encoder encoders_[rover::max_motors]{};
    int direction_[rover::max_motors]{};
    bool configured_{}, enabled_{}, failed_{};
    uint32_t last_servo_{}, last_sensor_{};
    rover::Sample sensors_{};
    float target_[rover::joints]{}, angle_[rover::joints]{};
};

bool EspIO::valid_config() {
    const auto& c = hardware;
    const auto& d = c.drive;
    const auto bounded = [](float value, float lo, float hi) { return value >= lo && value <= hi; };
    if (!c.confirmed || !c.profile || !*c.profile || std::strlen(c.profile) > 32
        || c.baud < 9600 || c.baud > 3000000 || c.pwm_hz < 50 || c.pwm_hz > 100000
        || c.pwm_bits < 8 || c.pwm_bits > 14 || (d.count != 2 && d.count != 4)
        || !bounded(d.pwm, .01f, 1) || !bounded(d.linear, .01f, 5)
        || !bounded(d.angular, .01f, 15) || !bounded(d.track, .01f, 5)
        || !bounded(d.wheel_speed, .01f, 5) || !bounded(d.accel, .01f, 20)
        || !bounded(d.metres_per_tick, 1e-10f, 10.f) || !bounded(d.kp, 0, 100)
        || !bounded(d.ki, 0, 100) || !bounded(d.kd, 0, 100) || d.stall_ms < 100 || d.stall_ms > 5000
        || !bounded(c.minimum_voltage, .1f, 99.f) || !bounded(c.maximum_voltage, c.minimum_voltage+.05f, 100)
        || !bounded(c.max_abs_amps, .01f, 1000)) return false;
    int used[rover::max_motors*5 + rover::joints + 6];
    int n = 0;
    const auto pin = [&](int gpio, bool output, bool optional = false) {
        if (gpio == -1 && optional) return true;
        if (gpio < 0 || gpio >= 64 || !digitalPinIsValid(gpio)
            || (output && !digitalPinCanOutput(gpio)) || std::find(used, used+n, gpio) != used+n) return false;
        used[n++] = gpio;
        return true;
    };
    if (!pin(c.enable, true) || !pin(c.interlock, false) || !pin(c.capture, false, true)) return false;
    if (!pin(c.voltage.pin, false) || !pin(c.current.pin, false) || !pin(c.distance.pin, false, true)) return false;
    for (const auto* sensor : {&c.voltage, &c.current, &c.distance}) {
        if (sensor->pin >= 0 && (digitalPinToAnalogChannel(sensor->pin) < 0 || !std::isfinite(sensor->offset)
            || !std::isfinite(sensor->scale_per_mv) || sensor->scale_per_mv == 0)) return false;
    }
    bool left = false, right = false;
    for (int i = 0; i < d.count; ++i) {
        const auto& m = c.motors[i];
        if (!pin(m.pwm, true) || !pin(m.direction, true) || !pin(m.direction_b, true, true)
            || !pin(m.encoder_a, false) || !pin(m.encoder_b, false) || std::abs(d.side[i]) != 1) return false;
        left |= d.side[i] == -1;
        right |= d.side[i] == 1;
    }
    for (int i = 0; i < rover::joints; ++i) {
        const auto& s = c.servos[i];
        const auto& b = c.servo_limits[i];
        if (!pin(s.pwm, true) || s.pulse_min_us < 100 || s.pulse_max_us > 3000
            || s.pulse_max_us <= s.pulse_min_us || !bounded(b.minimum, 0, 179)
            || !bounded(b.maximum, b.minimum+1, 180) || !bounded(s.max_deg_s, 1, 360)
            || !bounded(s.initial, b.minimum, b.maximum)) return false;
    }
    return left && right;
}

bool EspIO::begin() {
    if (!valid_config()) return false;
    digitalWrite(hardware.enable, !hardware.enable_high);
    pinMode(hardware.enable, OUTPUT);
    digitalWrite(hardware.enable, !hardware.enable_high);
    pinMode(hardware.interlock, INPUT_PULLUP);
    if (hardware.capture >= 0) pinMode(hardware.capture, INPUT_PULLUP);
    for (int i = 0; i < hardware.drive.count; ++i) {
        const auto& m = hardware.motors[i];
        pinMode(m.direction, OUTPUT);
        if (m.direction_b >= 0) pinMode(m.direction_b, OUTPUT);
        if (!ledcAttach(m.pwm, hardware.pwm_hz, hardware.pwm_bits) || !ledcWrite(m.pwm, 0)) return false;
        auto& e = encoders_[i];
        e.a = m.encoder_a;
        e.b = m.encoder_b;
        e.inverted = m.encoder_inverted;
        pinMode(e.a, INPUT_PULLUP);
        pinMode(e.b, INPUT_PULLUP);
        e.previous = (digitalRead(e.a) << 1) | digitalRead(e.b);
        attachInterruptArg(e.a, edge, &e, CHANGE);
        attachInterruptArg(e.b, edge, &e, CHANGE);
    }
    for (int i = 0; i < rover::joints; ++i) {
        const auto& s = hardware.servos[i];
        if (!ledcAttach(s.pwm, 50, 14) || !ledcWrite(s.pwm, 0)) return false;
        target_[i] = angle_[i] = s.initial;
    }
    configured_ = true;
    service(millis());
    return true;
}

bool EspIO::ready() {
    return configured_ && !failed_ && digitalRead(hardware.interlock) != hardware.interlock_high
           && sensors_.volts >= hardware.minimum_voltage && sensors_.volts <= hardware.maximum_voltage
           && std::abs(sensors_.amps) <= hardware.max_abs_amps;
}

rover::Sample EspIO::sample() {
    auto result = sensors_;
    for (int i = 0; i < hardware.drive.count; ++i) result.ticks[i] = static_cast<int32_t>(encoders_[i].ticks);
    if (configured_ && hardware.capture >= 0) result.capture = digitalRead(hardware.capture) == hardware.capture_high;
    return result;
}

void EspIO::enable(bool enabled) {
    enabled_ = configured_ && enabled;
    if (!configured_) return;
    digitalWrite(hardware.enable, enabled_ == hardware.enable_high);
    if (!enabled_) {
        for (int i = 0; i < rover::joints; ++i) {
            ledcWrite(hardware.servos[i].pwm, 0);
            target_[i] = angle_[i];
        }
    }
}

void EspIO::motors(const float* pwm) {
    if (!configured_) return;
    for (int i = 0; i < hardware.drive.count; ++i) {
        const auto& m = hardware.motors[i];
        const auto value = enabled_ ? std::clamp(pwm[i], -hardware.drive.pwm, hardware.drive.pwm) : 0;
        const auto count = std::lround(std::abs(value) * ((1U << hardware.pwm_bits) - 1U));
        const int direction = ((value >= 0) != m.motor_inverted) ? 1 : -1;
        if (direction != direction_[i] && value != 0) {
            if (!ledcWrite(m.pwm, 0)) failed_ = true;
            if (m.direction_b >= 0) digitalWrite(m.direction_b, LOW);
            digitalWrite(m.direction, direction > 0);
            if (m.direction_b >= 0) digitalWrite(m.direction_b, direction < 0);
            direction_[i] = direction;
        }
        if (!ledcWrite(m.pwm, count)) failed_ = true;
    }
    if (failed_) enable(false);
}

void EspIO::service(uint32_t now) {
    if (!configured_) return;
    if (now - last_sensor_ >= 25 || !last_sensor_) {
        last_sensor_ = now;
        sensors_.volts = read_analog(hardware.voltage);
        sensors_.amps = read_analog(hardware.current);
        sensors_.distance = hardware.distance.pin < 0 ? -1 : read_analog(hardware.distance);
        sensors_.percent = 100 * std::clamp((sensors_.volts - hardware.minimum_voltage)
                           / (hardware.maximum_voltage - hardware.minimum_voltage), 0.f, 1.f);
    }
    const auto elapsed = now - last_servo_;
    if (elapsed < 5) return;
    last_servo_ = now;
    if (!enabled_) return;
    for (int i = 0; i < rover::joints; ++i) {
        const auto& servo = hardware.servos[i];
        const float travel = servo.max_deg_s * elapsed / 1000.f;
        angle_[i] += std::clamp(target_[i] - angle_[i], -travel, travel);
        const float pulse = servo.pulse_min_us + (servo.pulse_max_us-servo.pulse_min_us)*angle_[i]/180.f;
        if (!ledcWrite(servo.pwm, std::lround(pulse * 16384.f / 20000.f))) failed_ = true;
    }
    if (failed_) enable(false);
}

EspIO io;
rover::Controller* controller;
char frame[rover::frame_capacity], reply[rover::frame_capacity];
char outgoing[rover::frame_capacity];
size_t used;
size_t tx_start, tx_end;
bool discard;
}

void setup() {
    io.begin();
    static rover::Controller control(io, hardware.profile, hardware.drive, hardware.servo_limits);
    controller = &control;
    Serial.begin(hardware.baud);
    enableLoopWDT();
}

void loop() {
    const auto now = millis();
    controller->tick(now);
    io.service(now);
    // Process a bounded batch and recheck the watchdog on every complete frame.
    for (int count = 0; count < 128 && Serial.available(); ++count) {
        const int byte = Serial.read();
        if (byte == '\n') {
            if (!discard) {
                frame[used] = '\0';
                if (controller->accept(frame, millis(), reply) && tx_start == tx_end) {
                    tx_start = 0;
                    tx_end = std::strlen(reply);
                    std::memcpy(outgoing, reply, tx_end);
                }
            }
            used = 0;
            discard = false;
        } else if (byte <= 0 || byte > 127 || used >= sizeof(frame)-2) {
            discard = true;
        } else if (!discard) {
            frame[used++] = static_cast<char>(byte);
        }
    }
    const int room = Serial.availableForWrite();
    if (room > 0 && tx_start < tx_end) {
        const auto count = std::min(tx_end - tx_start, static_cast<size_t>(room));
        tx_start += Serial.write(reinterpret_cast<const uint8_t*>(outgoing + tx_start), count);
    }
    delay(1);
}
