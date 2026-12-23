#pragma once

#include "ge/core/hash.hpp"
#include "ge/core/state.hpp"

#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace ge::app {

/// The two mixes a player sets the volume of: the music, and every other sound.
enum class AudioBus : std::uint8_t { Effects = 0, Music = 1 };

/// A sound being played, as the device knows it; 0 is none (an unknown sound, no sound card).
using Voice = std::uint32_t;

/// How to start a sound.
struct SoundStart {
    /// Its name in the game's bank (the file name in `sounds/`, without extension).
    std::string_view sound;
    /// 0 silent to 1 as recorded (more is louder still); the player's volumes come on top.
    float volume = 1.0F;
    /// 1 as recorded; 2 an octave higher and twice as fast, 0.5 an octave lower.
    float pitch = 1.0F;
    /// Comes back to its start at its end, until it is stopped.
    bool loop = false;
    AudioBus bus = AudioBus::Effects;
    /// It comes from a side, `pan` (-1 the left ear only, 0 both, 1 the right one only), which
    /// `set_pan` moves while it plays. A sound that is not placed stays as recorded.
    bool placed = false;
    float pan = 0.0F;
};

/// Where sounds go. A window backend plays them; the two below let a game run
/// with no sound card at all. Like rendering, sound is presentation: game logic
/// decides that "coin" must be heard, a separate system asks the device.
///
/// Sounds started together are heard together, the same one several times over too. A sound
/// that does not loop ends by itself; a looping one plays until it is stopped.
class AudioDevice {
public:
    AudioDevice() = default;
    AudioDevice(const AudioDevice&) = delete;
    AudioDevice& operator=(const AudioDevice&) = delete;
    AudioDevice(AudioDevice&&) = delete;
    AudioDevice& operator=(AudioDevice&&) = delete;
    virtual ~AudioDevice() = default;

    /// Starts a sound; 0 when it cannot be played (an unknown name, no sound card).
    virtual Voice start(const SoundStart& sound) = 0;

    /// Plays the sound with this name, once, as recorded.
    void play(std::string_view sound) { static_cast<void>(start(SoundStart{sound})); }

    /// The volume of a sound being played (as `SoundStart::volume`). Nothing for a voice that
    /// ended or is unknown.
    virtual void set_volume(Voice voice, float volume) {
        (void)voice;
        (void)volume;
    }

    /// The side a sound started `placed` comes from (as `SoundStart::pan`). Nothing for another.
    virtual void set_pan(Voice voice, float pan) {
        (void)voice;
        (void)pan;
    }

    /// Stops a sound at once. Nothing for a voice that ended or is unknown.
    virtual void stop(Voice voice) { (void)voice; }

    /// Stops every sound at once (another play begins).
    virtual void stop_all() {}

    /// The player's volumes, 0 to 1: of everything, of the music, of the other sounds.
    virtual void set_mix(float master, float music, float effects) {
        (void)master;
        (void)music;
        (void)effects;
    }
};

/// Plays nothing. The default: a game with no sound card still runs.
class NullAudio final : public AudioDevice {
public:
    Voice start(const SoundStart& /*sound*/) override { return 0; }
};

/// Plays nothing but remembers every request, so a test can check what the
/// game asked for ("the coin sound was played") without a sound card. Its voices never end
/// by themselves.
class RecordingAudio final : public AudioDevice {
public:
    /// A sound it was asked to start, and what became of it.
    struct Started {
        std::string sound;
        float volume = 1.0F;
        float pitch = 1.0F;
        bool loop = false;
        AudioBus bus = AudioBus::Effects;
        bool stopped = false;
        bool placed = false;
        float pan = 0.0F;
    };

    Voice start(const SoundStart& sound) override {
        played_.emplace_back(sound.sound);
        started_.push_back(Started{std::string(sound.sound), sound.volume, sound.pitch, sound.loop,
                                   sound.bus, false, sound.placed, sound.pan});
        return static_cast<Voice>(started_.size());
    }

    void set_volume(Voice voice, float volume) override {
        if (Started* found = at(voice); found != nullptr) {
            found->volume = volume;
        }
    }

    void set_pan(Voice voice, float pan) override {
        if (Started* found = at(voice); found != nullptr && found->placed) {
            found->pan = pan;
        }
    }

    void stop(Voice voice) override {
        if (Started* found = at(voice); found != nullptr) {
            found->stopped = true;
        }
    }

    void stop_all() override {
        for (Started& item : started_) {
            item.stopped = true;
        }
    }

    void set_mix(float master, float music, float effects) override {
        mix_ = {master, music, effects};
    }

    /// The names of the sounds started, in order.
    [[nodiscard]] const std::vector<std::string>& played() const noexcept { return played_; }
    /// Everything started, in order: voice n is item n - 1.
    [[nodiscard]] const std::vector<Started>& started() const noexcept { return started_; }
    /// The sounds started and not stopped (the looping ones still heard, for instance).
    [[nodiscard]] std::size_t playing() const {
        std::size_t count = 0;
        for (const Started& item : started_) {
            count += item.stopped ? 0U : 1U;
        }
        return count;
    }
    /// The last mix set: master, music, effects.
    [[nodiscard]] const std::vector<float>& mix() const noexcept { return mix_; }
    void clear() {
        played_.clear();
        started_.clear();
    }

private:
    Started* at(Voice voice) {
        return voice == 0 || voice > started_.size() ? nullptr : &started_[voice - 1];
    }

    std::vector<std::string> played_;
    std::vector<Started> started_;
    std::vector<float> mix_ = {1.0F, 1.0F, 1.0F};
};

/// The audio device of an app, stored in the world as a resource. `App`
/// installs a `NullAudio`; a window backend or a test replaces it. Not part of
/// the world fingerprint, for the same reason as `RenderBackend`.
class AudioBackend {
public:
    static constexpr AfterLoad after_load = AfterLoad::Outside;

    AudioBackend() : device_(std::make_shared<NullAudio>()) {}
    explicit AudioBackend(std::shared_ptr<AudioDevice> device) : device_(std::move(device)) {}

    [[nodiscard]] AudioDevice& device() const noexcept { return *device_; }

    void hash(Hasher& /*hasher*/) const noexcept {}

private:
    std::shared_ptr<AudioDevice> device_;
};

} // namespace ge::app
