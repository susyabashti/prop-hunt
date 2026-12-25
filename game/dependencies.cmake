# Open source libraries the shared game uses. Fetched once at configure time, pinned by hash.
include(FetchContent)

# The app ships the licence texts in content/licences. This notices when a new version brings another one.
function(expect_licence ours theirs)
  file(SHA256 ${PROJECT_SOURCE_DIR}/content/licences/${ours} here)
  file(SHA256 ${theirs} there)
  if(NOT here STREQUAL there)
    message(FATAL_ERROR "content/licences/${ours} is not the text in ${theirs}. Copy the new one, and check licences.json.")
  endif()
endfunction()

# Jolt Physics: solid shapes, and the questions movement and shooting ask about them.
set(GENERATE_DEBUG_SYMBOLS OFF CACHE BOOL "" FORCE)
set(OVERRIDE_CXX_FLAGS OFF CACHE BOOL "" FORCE)
set(CROSS_PLATFORM_DETERMINISTIC ON CACHE BOOL "" FORCE)  # A Mac client and a Linux server must agree.
set(INTERPROCEDURAL_OPTIMIZATION OFF CACHE BOOL "" FORCE)
set(FLOATING_POINT_EXCEPTIONS_ENABLED OFF CACHE BOOL "" FORCE)
set(ENABLE_ALL_WARNINGS OFF CACHE BOOL "" FORCE)
set(ENABLE_OBJECT_STREAM OFF CACHE BOOL "" FORCE)
set(ENABLE_INSTALL OFF CACHE BOOL "" FORCE)
set(DEBUG_RENDERER_IN_DEBUG_AND_RELEASE OFF CACHE BOOL "" FORCE)
set(PROFILER_IN_DEBUG_AND_RELEASE OFF CACHE BOOL "" FORCE)
foreach(feature USE_AVX USE_AVX2 USE_LZCNT USE_TZCNT USE_F16C USE_FMADD)
  set(${feature} OFF CACHE BOOL "" FORCE)  # Any 64-bit server can run it.
endforeach()
foreach(feature JPH_USE_DX12 JPH_USE_VK JPH_USE_MTL JPH_USE_CPU_COMPUTE)
  set(${feature} OFF CACHE BOOL "" FORCE)
endforeach()
FetchContent_Declare(JoltPhysics
  URL https://codeload.github.com/jrouwe/JoltPhysics/tar.gz/refs/tags/v5.7.0
  URL_HASH SHA256=9a0a405f2375dc4bd9f72486c56e1cbc7794c6a62e42fc48fadea45dfc93dacc
  DOWNLOAD_NAME jolt-5.7.0.tar.gz
  SOURCE_SUBDIR Build
  EXCLUDE_FROM_ALL SYSTEM)
FetchContent_MakeAvailable(JoltPhysics)
expect_licence(jolt.txt ${joltphysics_SOURCE_DIR}/LICENSE)

# stb_vorbis: reads the game's sounds. One file in the public domain.
FetchContent_Declare(stb_vorbis
  URL https://raw.githubusercontent.com/nothings/stb/21866938dc8288aec83f31bb02e655a0d3847cd7/stb_vorbis.c
  URL_HASH SHA256=97a8febc738e6a29fafc8d8bc557c7f17ad3db7ba6544485f59395cc6008b764
  DOWNLOAD_NO_EXTRACT ON)
FetchContent_MakeAvailable(stb_vorbis)
add_library(stb_vorbis STATIC ${stb_vorbis_SOURCE_DIR}/stb_vorbis.c)
target_compile_definitions(stb_vorbis PRIVATE STB_VORBIS_NO_STDIO STB_VORBIS_NO_PUSHDATA_API)
target_compile_options(stb_vorbis PRIVATE -w)
target_include_directories(stb_vorbis SYSTEM INTERFACE ${stb_vorbis_SOURCE_DIR})

# Opus: makes voices small enough to send. BSD licence.
foreach(feature OPUS_BUILD_SHARED_LIBRARY OPUS_BUILD_TESTING OPUS_BUILD_PROGRAMS OPUS_INSTALL_PKG_CONFIG_MODULE OPUS_INSTALL_CMAKE_CONFIG_MODULE)
  set(${feature} OFF CACHE BOOL "" FORCE)
endforeach()
FetchContent_Declare(opus
  URL https://downloads.xiph.org/releases/opus/opus-1.6.1.tar.gz
  URL_HASH SHA256=6ffcb593207be92584df15b32466ed64bbec99109f007c82205f0194572411a1
  EXCLUDE_FROM_ALL SYSTEM)
FetchContent_MakeAvailable(opus)
expect_licence(opus.txt ${opus_SOURCE_DIR}/COPYING)
