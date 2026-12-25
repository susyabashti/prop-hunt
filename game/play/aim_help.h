// Makes a controller's stick as good for aiming as a mouse. Near something small the view turns slower, and when that
// thing moves the view goes along with part of it. It treats every object the same, a Prop, a decoy or a chair, so it
// never gives a hiding Prop away. And it never aims by itself: a player who touches no stick gets no help.
#pragma once
#include <span>

#include "input/controls.h"
#include "net/client.h"

namespace ph {

class Session;

class AimHelp {
public:
    // Once a frame, for Hunters.
    StickHelp update(const Session& session, float seconds);
    // The same for an eye anywhere.
    StickHelp look(float3 eye, float yaw, float pitch, std::span<const Client::Thing> things, const Solids& solids, float seconds);
    void forget() { on_ = {}, slow_ = 1; }

private:
    struct On {
        uint16_t id = 0, form = 0;   // 0 is nothing.
        float3 middle;               // Where it was.
    };
    On on_;
    float slow_ = 1;
};

}  // namespace ph
