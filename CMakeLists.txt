cmake_minimum_required(VERSION 3.28)

set(CMAKE_OSX_DEPLOYMENT_TARGET 26.0 CACHE STRING "Oldest macOS the game runs on")
set(CMAKE_OSX_ARCHITECTURES arm64 CACHE STRING "Apple silicon only")
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE RelWithDebInfo CACHE STRING "" FORCE)
endif()

project(FistfulOfProps VERSION 0.1.0 LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
add_compile_options(-Wall -Wextra -Wshadow)
add_compile_options(-ffp-contract=off)  # Apple silicon would round some sums differently, and the match must play out the same everywhere.
if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
  add_compile_options(-Wno-missing-field-initializers)  # It also warns about fields left out by name, which is fine.
endif()
enable_testing()

add_subdirectory(game)
add_subdirectory(tools/ui_atlas)
add_subdirectory(platforms/common)
add_subdirectory(platforms/server)
if(APPLE)
  enable_language(OBJCXX)
  add_subdirectory(platforms/macos)
endif()
