#include "protocol.h"

#include <algorithm>
#include <iostream>
#include <sstream>
#include <string>

class FakeIO final : public rover::IO {
public:
    bool permit = true;
    bool enabled = false;
    float pwm[4]{}, joints[3]{};
    uint32_t nonce = 1234;

    bool ready() override { return permit; }
    uint32_t challenge() override { return nonce++; }
    rover::Sample sample() override {
        rover::Sample result;
        result.volts = 12.3f;
        result.percent = 77;
        result.amps = 1.2f;
        result.distance = .8f;
        result.ticks[0] = -14;
        result.ticks[1] = 17;
        return result;
    }
    void enable(bool value) override { enabled = value; }
    void motors(const float* values) override { std::copy(values, values + 4, pwm); }
    void servo(int channel, float angle) override { joints[channel] = angle; }
};

int main() {
    FakeIO io;
    const rover::DriveLimits drive{2, {-1, 1}, .8f, .4f, 2.f, .3f, .62f, 1.8f,
                                   .0003f, .9f, .2f, 0, 300};
    const rover::ServoLimits bounds[3] = {{10, 165}, {15, 155}, {20, 155}};
    rover::Controller board(io, "native_test", drive, bounds);
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream input(line);
        uint32_t now;
        input >> now;
        std::string message;
        input >> message;
        if (message == "INTERLOCK") io.permit = false;
        if (message == "TICK" || message == "INTERLOCK") {
            board.tick(now);
            std::cout << io.enabled << ' ' << io.pwm[0] << ' ' << io.pwm[1] << ' '
                      << io.joints[0] << ' ' << io.joints[1] << ' ' << io.joints[2] << '\n';
        } else {
            char reply[rover::frame_capacity]{};
            const bool valid = board.accept(message.data(), now, reply);
            std::cout << (valid ? reply : "DROP\n");
        }
        std::cout << std::flush;
    }
}
