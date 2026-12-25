#include "audio/clip.h"

#include <cstdlib>

#define STB_VORBIS_HEADER_ONLY
#define STB_VORBIS_NO_STDIO
#define STB_VORBIS_NO_PUSHDATA_API
#include "stb_vorbis.c"

namespace ph {

bool decode_clip(std::span<const uint8_t> file, SoundClip& out, std::string& error) {
    int problem = 0;
    stb_vorbis* v = stb_vorbis_open_memory(file.data(), int(file.size()), &problem, nullptr);
    if (!v) return error = "is not an Ogg Vorbis file", false;
    const stb_vorbis_info info = stb_vorbis_get_info(v);
    const int frames = int(stb_vorbis_stream_length_in_samples(v));
    if (info.sample_rate != unsigned(kSampleRate) || info.channels < 1 || info.channels > 2 || frames <= 0) {
        stb_vorbis_close(v);
        return error = "must have 48,000 samples a second and one or two channels", false;
    }
    out.channels = info.channels;
    out.samples.assign(size_t(frames) * size_t(info.channels), 0);
    const int wanted = int(out.samples.size());
    int done = 0;
    while (done < wanted) {
        const int got = stb_vorbis_get_samples_short_interleaved(v, info.channels, out.samples.data() + done, wanted - done);
        if (got <= 0) break;
        done += got * info.channels;
    }
    stb_vorbis_close(v);
    out.frames = done / info.channels;
    out.samples.resize(size_t(done));
    if (!out.frames) return error = "holds no sound", false;
    return true;
}

}  // namespace ph
