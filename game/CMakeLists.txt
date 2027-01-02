# The shared game. Plain C++20 with no platform dependencies.
include(dependencies.cmake)

# Lists that are built in. A change to one of them runs CMake again.
set(ph_skins_file ${PROJECT_SOURCE_DIR}/content/rewards/skins.json)
set(ph_barrels_file ${PROJECT_SOURCE_DIR}/content/rewards/barrels.json)
set(ph_skin_sheets_file ${PROJECT_SOURCE_DIR}/content/ui/pictures/skin-sheets.json)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${ph_skins_file} ${ph_barrels_file} ${ph_skin_sheets_file})
file(READ ${ph_skins_file} PH_SKINS)
file(READ ${ph_barrels_file} PH_BARRELS)
file(READ ${ph_skin_sheets_file} PH_SKIN_SHEETS)
configure_file(assets/built_in.cpp.in ${CMAKE_CURRENT_BINARY_DIR}/built_in.cpp @ONLY)

add_library(game STATIC
  anim/clip.cpp
  ${CMAKE_CURRENT_BINARY_DIR}/built_in.cpp
  assets/glb.cpp
  assets/join.cpp
  assets/painting.cpp
  assets/simplify.cpp
  audio/breathing.cpp
  audio/clip.cpp
  audio/game_audio.cpp
  audio/hearing.cpp
  audio/match_sounds.cpp
  audio/menu_sounds.cpp
  audio/mixer.cpp
  audio/music.cpp
  audio/room.cpp
  audio/sound_bank.cpp
  audio/speech_codec.cpp
  audio/talk.cpp
  audio/voices.cpp
  core/bytes.cpp
  core/grid.cpp
  core/json.cpp
  core/math.cpp
  core/pages.cpp
  input/controls.cpp
  net/client.cpp
  net/knowledge.cpp
  net/local_link.cpp
  net/protocol.cpp
  net/replay.cpp
  net/server.cpp
  net/steady.cpp
  net/view.cpp
  play/aim_help.cpp
  play/armory.cpp
  play/at_ease.cpp
  play/carry.cpp
  play/cloth_brushes.cpp
  play/clutter.cpp
  play/effects.cpp play/effects_stage.cpp
  play/guest_hands.cpp
  play/hands.cpp
  play/hands_stage.cpp
  play/hosted_match.cpp
  play/hud.cpp
  play/hunter_figures.cpp
  play/magazines.cpp
  play/painted_weapons.cpp
  play/hunter_motion.cpp
  play/hunter_stage.cpp
  play/hunters.cpp
  play/jolts.cpp
  play/match_scene.cpp
  play/seen_surface.cpp
  play/menu_scene.cpp
  play/on_stage.cpp
  play/pieces.cpp
  play/playback.cpp
  play/recoil.cpp
  play/rehearsal.cpp
  play/session.cpp
  play/smoke.cpp
  play/stand_ins.cpp
  play/weapon_stage.cpp
  play/wardrobe.cpp
  play/weapon_view.cpp
  progress/barrels.cpp
  progress/honours.cpp
  progress/ledger.cpp
  progress/opening.cpp
  progress/posters.cpp
  progress/progress.cpp
  progress/skins.cpp
  render/arrange.cpp
  render/billow.cpp
  render/cloud.cpp
  render/detail.cpp
  render/eye.cpp
  render/look.cpp
  render/ray_tree.cpp
  render/surroundings.cpp
  render/view.cpp
  scene/greybox.cpp
  scene/light_card.cpp
  scene/map_scene.cpp
  scene/mesh_builder.cpp
  scene/puppet.cpp
  scene/slots.cpp
  sim/actor.cpp
  sim/bots.cpp
  sim/deeds.cpp
  sim/forms.cpp
  sim/map_file.cpp
  sim/match.cpp
  sim/paths.cpp
  sim/plaza.cpp
  sim/player.cpp
  sim/prop_looks.cpp
  sim/solids.cpp
  sim/walker.cpp
  sim/slide.cpp
  sim/weapons.cpp
  ui/account_page.cpp
  ui/account_state.cpp
  ui/arrival.cpp
  ui/atlas.cpp
  ui/catalogue.cpp
  ui/credits.cpp
  ui/credits_page.cpp
  ui/dialogs.cpp
  ui/draw.cpp
  ui/film_pen.cpp
  ui/hud.cpp
  ui/hunter_picker.cpp
  ui/hunter_show.cpp
  ui/interface.cpp
  ui/level_up.cpp
  ui/loadout.cpp
  ui/match_flow.cpp
  ui/map_picker.cpp
  ui/menus.cpp
  ui/opening.cpp
  ui/opening_film.cpp
  ui/owned.cpp
  ui/read_aloud.cpp
  ui/replay.cpp
  ui/results.cpp
  ui/badges.cpp
  ui/barrels.cpp
  ui/posters.cpp
  ui/prop_bench.cpp
  ui/rewards.cpp
  ui/rarity.cpp
  ui/belongings.cpp
  ui/inventory.cpp
  ui/sample_match.cpp
  ui/settings.cpp
  ui/settings_screen.cpp
  ui/spoken.cpp
  ui/ui.cpp)
target_include_directories(game PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
set_source_files_properties(ui/credits_page.cpp PROPERTIES COMPILE_DEFINITIONS PH_VERSION="${PROJECT_VERSION}")
find_package(Threads REQUIRED)
target_link_libraries(game PUBLIC Jolt Threads::Threads PRIVATE stb_vorbis opus)

add_executable(game_tests tests/tests.cpp tests/models.cpp tests/maps.cpp)
target_compile_definitions(game_tests PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(game_tests PRIVATE game)
add_test(NAME game COMMAND game_tests)

add_executable(movement_tests tests/movement_tests.cpp)
target_link_libraries(movement_tests PRIVATE game)
add_test(NAME movement COMMAND movement_tests)
add_executable(slide_tests tests/slide_tests.cpp)
target_link_libraries(slide_tests PRIVATE game)
add_test(NAME slide COMMAND slide_tests)

add_executable(swim_tests tests/swim_tests.cpp)
target_link_libraries(swim_tests PRIVATE game)
add_test(NAME swim COMMAND swim_tests)

add_executable(rules_tests tests/rules_tests.cpp)
target_link_libraries(rules_tests PRIVATE game)
add_test(NAME rules COMMAND rules_tests)

add_executable(progress_tests tests/progress_tests.cpp)
target_compile_definitions(progress_tests PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content" PH_RELEASED_SKINS="${CMAKE_CURRENT_SOURCE_DIR}/tests/released_skins.txt")
target_link_libraries(progress_tests PRIVATE game)
add_test(NAME progress COMMAND progress_tests)

add_executable(ledger_tests tests/ledger_tests.cpp)
target_link_libraries(ledger_tests PRIVATE game)
target_compile_definitions(ledger_tests PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
add_test(NAME ledger COMMAND ledger_tests)

add_executable(online_tests tests/online_tests.cpp)
target_link_libraries(online_tests PRIVATE game)
foreach(part near middling far secrets replays rest)
  add_test(NAME online-${part} COMMAND online_tests ${part})
endforeach()

add_executable(session_tests tests/session_tests.cpp)
target_link_libraries(session_tests PRIVATE game)
foreach(part hunter prop replays rest)
  add_test(NAME session-${part} COMMAND session_tests ${part})
endforeach()

# The interface tests draw every screen, so they need the letters and icons.
add_executable(interface_tests tests/interface_tests.cpp)
target_compile_definitions(interface_tests PRIVATE PH_UI_ATLAS="${PROJECT_BINARY_DIR}/tools/ui_atlas/ui.atlas" PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(interface_tests PRIVATE game)
add_dependencies(interface_tests ui_atlas_file)
add_test(NAME interface COMMAND interface_tests)

add_executable(opening_tests tests/opening_tests.cpp)
target_compile_definitions(opening_tests PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(opening_tests PRIVATE game)
add_test(NAME opening COMMAND opening_tests)

# Looks for words and buttons that run into each other. In parts, because it draws every screen in many ways.
add_executable(layout_tests tests/layout_tests.cpp)
target_compile_definitions(layout_tests PRIVATE PH_UI_ATLAS="${PROJECT_BINARY_DIR}/tools/ui_atlas/ui.atlas" PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(layout_tests PRIVATE game)
add_dependencies(layout_tests ui_atlas_file)
foreach(part 0 1 2 3)
  add_test(NAME layout-${part} COMMAND layout_tests ${part} 4)
endforeach()

add_executable(hunter_tests tests/hunter_tests.cpp)
target_compile_definitions(hunter_tests PRIVATE PH_UI_ATLAS="${PROJECT_BINARY_DIR}/tools/ui_atlas/ui.atlas" PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(hunter_tests PRIVATE game)
add_dependencies(hunter_tests ui_atlas_file)
foreach(part hunters weapons hands)
  add_test(NAME hunters-${part} COMMAND hunter_tests ${part})
endforeach()

add_executable(scene_tests tests/scene_tests.cpp)
target_compile_definitions(scene_tests PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(scene_tests PRIVATE game)
foreach(part hunter prop films replay)
  add_test(NAME scene-${part} COMMAND scene_tests ${part})
endforeach()

add_executable(effects_tests tests/effects_tests.cpp)
target_link_libraries(effects_tests PRIVATE game)
add_test(NAME effects COMMAND effects_tests)

add_executable(picture_tests tests/picture_tests.cpp)
target_link_libraries(picture_tests PRIVATE game)
add_test(NAME picture COMMAND picture_tests)

add_executable(feel_tests tests/feel_tests.cpp)
target_link_libraries(feel_tests PRIVATE game)
add_test(NAME feel COMMAND feel_tests)

add_executable(clutter_tests tests/clutter_tests.cpp)
target_link_libraries(clutter_tests PRIVATE game)
add_test(NAME clutter COMMAND clutter_tests)

add_executable(magazine_tests tests/magazine_tests.cpp)
target_compile_definitions(magazine_tests PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(magazine_tests PRIVATE game)
add_test(NAME magazines COMMAND magazine_tests)

add_executable(armory_tests tests/armory_tests.cpp)
target_compile_definitions(armory_tests PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(armory_tests PRIVATE game)
foreach(part models hands guests handling reloads running paint)
  add_test(NAME armory-${part} COMMAND armory_tests ${part})
endforeach()

add_executable(flow_tests tests/flow_tests.cpp)
target_compile_definitions(flow_tests PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(flow_tests PRIVATE game)
add_test(NAME flow COMMAND flow_tests)

add_executable(audio_tests tests/audio_tests.cpp)
target_compile_definitions(audio_tests PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(audio_tests PRIVATE game)
foreach(part mixer sounds match)
  add_test(NAME audio-${part} COMMAND audio_tests ${part})
endforeach()

add_executable(talk_tests tests/talk_tests.cpp)
target_link_libraries(talk_tests PRIVATE game)
add_test(NAME talk COMMAND talk_tests)

add_executable(bot_matches ${PROJECT_SOURCE_DIR}/tools/bot_matches.cpp)
target_link_libraries(bot_matches PRIVATE game)

add_executable(frame_cost ${PROJECT_SOURCE_DIR}/tools/frame_cost.cpp)
target_compile_definitions(frame_cost PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(frame_cost PRIVATE game)

add_executable(smoke_film ${PROJECT_SOURCE_DIR}/tools/smoke_film.cpp)
target_link_libraries(smoke_film PRIVATE game)

add_executable(match_sound ${PROJECT_SOURCE_DIR}/tools/match_sound.cpp)
target_compile_definitions(match_sound PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(match_sound PRIVATE game)

add_executable(shooting_range ${PROJECT_SOURCE_DIR}/tools/shooting_range.cpp)
target_compile_definitions(shooting_range PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(shooting_range PRIVATE game)

add_executable(ground_walk ${PROJECT_SOURCE_DIR}/tools/ground_walk.cpp)
target_compile_definitions(ground_walk PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(ground_walk PRIVATE game)

add_executable(map_check ${PROJECT_SOURCE_DIR}/tools/map_check.cpp)
target_link_libraries(map_check PRIVATE game)
add_executable(surface_check ${PROJECT_SOURCE_DIR}/tools/surface_check.cpp)
target_link_libraries(surface_check PRIVATE game)
add_executable(map_sample ${PROJECT_SOURCE_DIR}/tools/map_sample.cpp)
target_link_libraries(map_sample PRIVATE game)
foreach(map village workshop harbor kitchen gulch baths layover lido)
  add_test(NAME map-${map} COMMAND map_check ${map} ${PROJECT_SOURCE_DIR}/content)
  add_test(NAME surfaces-${map} COMMAND surface_check ${map} ${PROJECT_SOURCE_DIR}/content)
endforeach()

add_executable(motion_tests tests/motion_tests.cpp)
target_compile_definitions(motion_tests PRIVATE PH_CONTENT="${PROJECT_SOURCE_DIR}/content")
target_link_libraries(motion_tests PRIVATE game)
add_test(NAME motion COMMAND motion_tests)
