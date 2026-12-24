# The shared game. Plain C++20 with no platform dependencies.
add_library(game STATIC
  anim/clip.cpp
  assets/glb.cpp
  core/json.cpp
  core/math.cpp
  render/look.cpp
  render/view.cpp
  scene/map_scene.cpp
  scene/puppet.cpp
  scene/greybox.cpp
  scene/light_card.cpp
  scene/mesh_builder.cpp
  play/hands.cpp
  sim/forms.cpp
  sim/map_file.cpp
  sim/player.cpp)
target_include_directories(game PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})

add_executable(game_tests tests/tests.cpp tests/models.cpp tests/maps.cpp)
target_compile_definitions(game_tests PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(game_tests PRIVATE game)
add_test(NAME game COMMAND game_tests)
