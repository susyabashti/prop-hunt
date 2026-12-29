#include "core/bytes.h"

#if defined(__unix__) || defined(__APPLE__)
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#else
#include <fstream>
#include <iterator>
#endif

namespace ph {

SharedBytes open_file(const std::string& path) {
#if defined(__unix__) || defined(__APPLE__)
    const int file = open(path.c_str(), O_RDONLY | O_CLOEXEC);
    if (file < 0) return {};
    struct stat about;
    const size_t size = fstat(file, &about) == 0 && S_ISREG(about.st_mode) && about.st_size > 0 ? size_t(about.st_size) : 0;
    void* const at = size ? mmap(nullptr, size, PROT_READ, MAP_PRIVATE, file, 0) : MAP_FAILED;
    close(file);
    if (at == MAP_FAILED) return {};
    return {std::shared_ptr<const void>(at, [size](const void* p) { munmap(const_cast<void*>(p), size); }), {static_cast<const uint8_t*>(at), size}};
#else
    std::ifstream in(path, std::ios::binary);
    return std::vector<uint8_t>(std::istreambuf_iterator<char>(in), {});
#endif
}

}  // namespace ph
