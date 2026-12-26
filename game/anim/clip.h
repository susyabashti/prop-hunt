// Animations: how the parts of a model move over time, and mixing several at once.
#pragma once
#include <string>
#include <vector>

#include "core/math.h"

namespace ph {

constexpr int kMaxExpressions = 64;  // On one mesh.

// Where a node is, relative to its parent.
struct Joint {
    float3 move;
    float4 turn = {0, 0, 0, 1};  // A unit quaternion.
    float3 scale = float3(1.f);

    float4x4 matrix() const;
};

struct Node {
    std::string name;
    int parent = -1;
    Joint rest;
    int expressions = 0;  // How many the node's mesh has.
};

struct ClipEvent {
    float time = 0;
    std::string name;  // Such as `magazine-out` or `eject`.
};

// An expression to put on for part of a clip.
struct ClipFace {
    std::string name;  // Such as `happy`.
    float start = 0, end = 0;
};

struct Track {
    enum class Part : uint8_t { kMove, kTurn, kScale, kExpressions };
    enum class Between : uint8_t { kStep, kLinear, kCurve };

    int node = 0;
    Part part = Part::kMove;
    Between between = Between::kLinear;
    int width = 3;              // Numbers in one key.
    std::vector<float> times;   // Rising.
    std::vector<float> values;  // `width` for each time. Curves have three times that: way in, value, way out.

    // Writes `width` numbers.
    void sample(float time, float* out) const;
};

struct Clip {
    std::string name;
    float length = 0;
    std::vector<Track> tracks;
    std::vector<ClipEvent> events;  // In order of time.
    std::vector<ClipFace> faces{};
};

// Where every node of a model is at one moment, and how strongly each expression shows.
struct Stance {
    std::vector<Joint> joints;        // One for each node.
    std::vector<int> first_expression;  // Where each node's expressions start in the list below.
    std::vector<float> expressions;

    static Stance rest(const std::vector<Node>& nodes);

    // Moves this pose towards the clip's at `time`. 1 replaces it, 0 leaves it alone.
    // Nodes without a track go towards `rest`, so a clip never inherits a leftover from the one before.
    void mix_in(const Clip& clip, float time, float amount, const std::vector<Node>& nodes);

    // Every node's place in the model.
    void place(const std::vector<Node>& nodes, std::vector<float4x4>& out) const;
};

// Plays clips on one model. A new clip fades in over the old one.
class ClipPlayer {
public:
    // Starts `clip` from the beginning, or `from` seconds into it without the events before that. The clip must outlive the player.
    void play(const Clip& clip, bool loop, float fade_seconds = 0.12f, float from = 0);
    // Starts `clip` the moment the newest one ends, with no gap and no blend. Several follow each other in order.
    // play() forgets the ones that have not started.
    void then(const Clip& clip) { next_.push_back(&clip); }
    // Moves time on. Names of events passed on the way are added to `events`.
    void advance(float seconds, std::vector<const ClipEvent*>* events = nullptr);
    void pose(const std::vector<Node>& nodes, Stance& out) const;

    const Clip* clip() const { return playing_.empty() ? nullptr : playing_.back().clip; }
    float time() const { return playing_.empty() ? 0 : playing_.back().time; }
    bool finished() const { return next_.empty() && (playing_.empty() || (!playing_.back().loop && playing_.back().time >= playing_.back().clip->length)); }

private:
    struct Playing {
        const Clip* clip;
        float time, fade, age;
        bool loop, begun = false;
    };
    void step(float seconds, std::vector<const ClipEvent*>* events);

    std::vector<Playing> playing_;  // Oldest first. The last one is the newest.
    std::vector<const Clip*> next_;
};

}  // namespace ph
