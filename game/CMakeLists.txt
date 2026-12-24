# The shared game. Plain C++20 with no platform dependencies.
include(dependencies.cmake)

add_library(game STATIC
  core/math.cpp
  render/look.cpp
  render/view.cpp
  scene/greybox.cpp
  scene/light_card.cpp
  scene/mesh_builder.cpp
  sim/forms.cpp
  sim/plaza.cpp
  sim/player.cpp
  sim/solids.cpp
  sim/walker.cpp
  sim/weapons.cpp)
target_include_directories(game PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
target_link_libraries(game PUBLIC Jolt)

add_executable(game_tests tests/tests.cpp)
target_link_libraries(game_tests PRIVATE game)
add_test(NAME game COMMAND game_tests)

add_executable(match_tests tests/match_tests.cpp)
target_link_libraries(match_tests PRIVATE game)
add_test(NAME match COMMAND match_tests)
