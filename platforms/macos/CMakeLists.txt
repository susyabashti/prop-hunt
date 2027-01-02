# The native Mac app.

# GitHub's Macs have a virtual graphics chip that cannot trace rays. With this off, ordinary shaders do that work, which
# is slower: see game/render/ray_tree.h. Nothing else about the game changes.
option(PH_RAY_TRACING "The graphics chip of this Mac can trace rays" ON)
set(can_draw ON)
if(NOT PH_RAY_TRACING)
  add_compile_definitions(PH_RAYS_BY_HAND=1)
  set(by_hand -include ${CMAKE_CURRENT_SOURCE_DIR}/metal/shaders/rays_by_hand.h)
  # The chip of GitHub's Intel Macs cannot draw the game at all. There everything is only compiled.
  if(NOT CMAKE_OSX_ARCHITECTURES STREQUAL arm64)
    set(can_draw OFF)
  endif()
else()
  add_compile_definitions(PH_RAYS_BY_HAND=0)
endif()

set(shader_dir ${CMAKE_CURRENT_SOURCE_DIR}/metal/shaders)
file(GLOB shader_headers CONFIGURE_DEPENDS ${shader_dir}/*.h)
set(airs)
foreach(name surface effects screen motion bake bend paint ui hunter opening)
  set(air ${CMAKE_CURRENT_BINARY_DIR}/${name}.air)
  add_custom_command(
    OUTPUT ${air}
    COMMAND xcrun metal -std=metal3.2 -mmacosx-version-min=${CMAKE_OSX_DEPLOYMENT_TARGET} -O2 -Wall -fpreserve-invariance -gline-tables-only -frecord-sources
            -I ${PROJECT_SOURCE_DIR}/game -I ${shader_dir} -c ${shader_dir}/${name}.metal -o ${air}
    DEPENDS ${shader_dir}/${name}.metal ${shader_headers} ${PROJECT_SOURCE_DIR}/game/render/gpu_types.h ${PROJECT_SOURCE_DIR}/game/render/ui_types.h
            ${PROJECT_SOURCE_DIR}/game/render/shading.h ${PROJECT_SOURCE_DIR}/game/render/sprites.h ${PROJECT_SOURCE_DIR}/game/render/cloud.h ${PROJECT_SOURCE_DIR}/game/render/grass.h ${PROJECT_SOURCE_DIR}/game/render/cloth.h ${PROJECT_SOURCE_DIR}/game/render/reach.h
            ${PROJECT_SOURCE_DIR}/game/render/paint.h ${PROJECT_SOURCE_DIR}/game/render/stage.h ${PROJECT_SOURCE_DIR}/game/render/display.h
            ${PROJECT_SOURCE_DIR}/game/render/motion.h ${PROJECT_SOURCE_DIR}/game/render/opening.h
            ${PROJECT_SOURCE_DIR}/game/core/shader_compat.h
    VERBATIM)
  list(APPEND airs ${air})
endforeach()
set(metallib ${CMAKE_CURRENT_BINARY_DIR}/shaders.metallib)
add_custom_command(OUTPUT ${metallib} COMMAND xcrun metal -frecord-sources -o ${metallib} ${airs} DEPENDS ${airs} VERBATIM)
if(NOT PH_RAY_TRACING)  # The shader for the light once more, but tracing by hand.
  set(hand_library ${CMAKE_CURRENT_BINARY_DIR}/bake-by-hand.metallib)
  add_custom_command(OUTPUT ${hand_library}
    COMMAND xcrun metal -std=metal3.2 -mmacosx-version-min=${CMAKE_OSX_DEPLOYMENT_TARGET} -O2 -Wall ${by_hand}
            -I ${PROJECT_SOURCE_DIR}/game -I ${shader_dir} -o ${hand_library} ${shader_dir}/bake.metal
    DEPENDS ${shader_dir}/bake.metal ${shader_headers} ${PROJECT_SOURCE_DIR}/game/render/ray_tree.h ${PROJECT_SOURCE_DIR}/game/render/gpu_types.h
            ${PROJECT_SOURCE_DIR}/game/render/shading.h ${PROJECT_SOURCE_DIR}/game/core/shader_compat.h
    VERBATIM)
endif()
set_source_files_properties(${metallib} ${hand_library} ${UI_ATLAS} PROPERTIES MACOSX_PACKAGE_LOCATION Resources GENERATED TRUE)

file(GLOB ui_pictures CONFIGURE_DEPENDS ${PROJECT_SOURCE_DIR}/content/ui/pictures/*.png ${PROJECT_SOURCE_DIR}/content/ui/pictures/*.jpg
  ${PROJECT_SOURCE_DIR}/content/ui/pictures/*.webp)
set_source_files_properties(${ui_pictures} PROPERTIES MACOSX_PACKAGE_LOCATION Resources/pictures)

# Draws a picture of every Prop for the menus, from the finished models. Only again when one changes.
set(shot_library ${CMAKE_CURRENT_BINARY_DIR}/shot.metallib)
add_custom_command(OUTPUT ${shot_library}
  COMMAND xcrun metal -std=metal3.2 -mmacosx-version-min=${CMAKE_OSX_DEPLOYMENT_TARGET} -O2 -Wall ${by_hand}
          -I ${PROJECT_SOURCE_DIR}/game -I ${shader_dir} -I ${CMAKE_CURRENT_SOURCE_DIR} -o ${shot_library} ${CMAKE_CURRENT_SOURCE_DIR}/form_pictures/shot.metal
  DEPENDS form_pictures/shot.metal form_pictures/shot.h ${shader_headers} ${PROJECT_SOURCE_DIR}/game/render/gpu_types.h ${PROJECT_SOURCE_DIR}/game/render/shading.h
          ${PROJECT_SOURCE_DIR}/game/render/ray_tree.h
  VERBATIM)
add_executable(form_pictures form_pictures/main.mm ${shot_library})
target_include_directories(form_pictures PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_options(form_pictures PRIVATE -fobjc-arc)
target_link_libraries(form_pictures PRIVATE game "-framework Foundation" "-framework Metal" "-framework MetalKit" "-framework CoreGraphics" "-framework ImageIO")
file(GLOB prop_models CONFIGURE_DEPENDS ${PROJECT_SOURCE_DIR}/content/props/*/*.glb)
set(form_pictures)
foreach(model ${prop_models})
  get_filename_component(id ${model} NAME_WE)
  list(APPEND form_pictures ${CMAKE_CURRENT_BINARY_DIR}/form-pictures/form-${id}.png)
endforeach()
add_custom_command(OUTPUT ${form_pictures}
  COMMAND form_pictures ${PROJECT_SOURCE_DIR}/content ${shot_library} ${CMAKE_CURRENT_BINARY_DIR}/form-pictures
  DEPENDS form_pictures ${shot_library} ${prop_models} VERBATIM)
set_source_files_properties(${form_pictures} PROPERTIES MACOSX_PACKAGE_LOCATION Resources/pictures GENERATED TRUE)
if(NOT can_draw)
  set(form_pictures)
endif()

# The icon in the Dock and Finder. art/logo/make.py makes its picture.
set(icon_files ${CMAKE_CURRENT_BINARY_DIR}/icon/Assets.car ${CMAKE_CURRENT_BINARY_DIR}/icon/AppIcon.icns)
add_custom_command(OUTPUT ${icon_files}
  COMMAND ${CMAKE_COMMAND} -E make_directory ${CMAKE_CURRENT_BINARY_DIR}/icon
  COMMAND xcrun actool ${CMAKE_CURRENT_SOURCE_DIR}/AppIcon.icon --compile ${CMAKE_CURRENT_BINARY_DIR}/icon --app-icon AppIcon --platform macosx
          --minimum-deployment-target ${CMAKE_OSX_DEPLOYMENT_TARGET} --output-partial-info-plist ${CMAKE_CURRENT_BINARY_DIR}/icon/icon.plist
          --output-format human-readable-text --warnings --errors
  DEPENDS AppIcon.icon/icon.json AppIcon.icon/Assets/barrel.png VERBATIM)
set_source_files_properties(${icon_files} PROPERTIES MACOSX_PACKAGE_LOCATION Resources GENERATED TRUE)

add_executable(FistfulOfProps MACOSX_BUNDLE app/main.mm app/chip_watch.mm app/effects_pictures.mm app/game_window.mm app/hunter_pictures.mm app/input.mm app/interface_host.mm app/match_pictures.mm app/match_world.mm app/menu_world.mm app/menus_check.mm app/hitch_check.mm app/memory_check.mm
  app/offscreen.mm app/opening_view.mm app/pad_rumble.mm app/settings_check.mm audio/microphone.mm audio/sound_output.mm metal/effects_renderer.mm metal/finish_painter.mm metal/hunter_renderer.mm metal/light_file.mm metal/motion.mm metal/opening_film.mm metal/pictures.mm metal/renderer.mm metal/scene_images.mm
  metal/ui_renderer.mm metal/upscaling.mm ${metallib} ${UI_ATLAS} ${ui_pictures} ${form_pictures} ${icon_files})
target_sources(FistfulOfProps PRIVATE ${hand_library})  # Empty where the chip can trace rays.
target_sources(FistfulOfProps PRIVATE audio/system_voice.mm online/http_post.mm online/kept_account.mm app/own_files.mm)
# Where friends in different homes meet: see docs/architecture/online-lobbies.md. Without it they play on the same network.
set(PH_LOBBY_SERVICE "" CACHE STRING "The address of the lobby service, such as https://play.example.com")
set_source_files_properties(app/game_window.mm PROPERTIES COMPILE_DEFINITIONS PH_LOBBY_SERVICE="${PH_LOBBY_SERVICE}")
add_dependencies(FistfulOfProps ui_atlas_file)
target_include_directories(FistfulOfProps PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_options(FistfulOfProps PRIVATE -fobjc-arc)
target_link_libraries(FistfulOfProps PRIVATE game network "-framework AppKit" "-framework IOKit" "-framework Metal" "-framework MetalFX" "-framework QuartzCore"
  ate "-framework GameController" "-framework CoreHaptics" "-framework ImageIO" "-framework MetalKit" "-framework UniformTypeIdentifiers" "-framework AVFoundation" "-framework AVFAudio" "-framework AudioToolbox" "-framework CoreAudio" "-framework Security" compression)
set_target_properties(FistfulOfProps PROPERTIES
  OUTPUT_NAME "A Fistful of Props"
  MACOSX_BUNDLE_INFO_PLIST ${CMAKE_CURRENT_SOURCE_DIR}/Info.plist.in)

# The app reads maps and props from inside itself. While developing, that is a link to the repo's own folder.
add_custom_command(TARGET FistfulOfProps POST_BUILD COMMAND ${CMAKE_COMMAND} -E create_symlink
  ${PROJECT_SOURCE_DIR}/content "$<TARGET_BUNDLE_CONTENT_DIR:FistfulOfProps>/Resources/content"
  COMMAND ${CMAKE_COMMAND} -E create_symlink ${CMAKE_CURRENT_BINARY_DIR}/packed-pictures "$<TARGET_BUNDLE_CONTENT_DIR:FistfulOfProps>/Resources/packed-pictures"
  COMMAND ${CMAKE_COMMAND} -E create_symlink ${CMAKE_CURRENT_BINARY_DIR}/packed-light "$<TARGET_BUNDLE_CONTENT_DIR:FistfulOfProps>/Resources/packed-light"
  COMMAND ${CMAKE_COMMAND} -E create_symlink ${CMAKE_CURRENT_BINARY_DIR}/hunter-pictures "$<TARGET_BUNDLE_CONTENT_DIR:FistfulOfProps>/Resources/hunter-pictures" VERBATIM)

# macOS remembers an app's icon and Info.plist, and only looks again when the app itself has a new date. A build changes
# files inside the app and leaves that date alone. Xcode ends its builds with the same two steps. Now and then macOS does
# not let the date of a fresh app be changed. Only the icon's looks depend on it, so that does not stop a build.
set(lsregister /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister)
add_custom_command(OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/app-shown.done
  COMMAND /bin/sh -c "touch \"$2\"; \"$1\" -f \"$2\"; true" sh ${lsregister} "$<TARGET_BUNDLE_DIR:FistfulOfProps>"
  COMMAND ${CMAKE_COMMAND} -E touch ${CMAKE_CURRENT_BINARY_DIR}/app-shown.done
  DEPENDS FistfulOfProps ${icon_files} Info.plist.in VERBATIM)
add_custom_target(app_shown ALL DEPENDS ${CMAKE_CURRENT_BINARY_DIR}/app-shown.done)

# Compresses the pictures of the models, the fabrics and the pictures of the interface. Only new ones are done, so this is slow the first time only.
file(GLOB_RECURSE models CONFIGURE_DEPENDS ${PROJECT_SOURCE_DIR}/content/*.glb)
add_custom_command(OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/packed-pictures.done
  COMMAND FistfulOfProps --pack-pictures ${PROJECT_SOURCE_DIR}/content ${CMAKE_CURRENT_BINARY_DIR}/packed-pictures
  COMMAND ${CMAKE_COMMAND} -E touch ${CMAKE_CURRENT_BINARY_DIR}/packed-pictures.done
  DEPENDS ${models} ${PROJECT_SOURCE_DIR}/content/fabrics/fabrics.jpg ${ui_pictures} ${form_pictures} metal/pictures.mm VERBATIM)
add_custom_target(packed_pictures ALL DEPENDS ${CMAKE_CURRENT_BINARY_DIR}/packed-pictures.done)
add_dependencies(packed_pictures FistfulOfProps)

# Draws the portraits and gloves of the Hunters for the menus, from their models.
file(GLOB hunter_files CONFIGURE_DEPENDS ${PROJECT_SOURCE_DIR}/content/characters/*)
add_custom_command(OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/hunter-pictures.done
  COMMAND FistfulOfProps --pack-hunters ${PROJECT_SOURCE_DIR}/content ${CMAKE_CURRENT_BINARY_DIR}/hunter-pictures
  COMMAND ${CMAKE_COMMAND} -E touch ${CMAKE_CURRENT_BINARY_DIR}/hunter-pictures.done
  DEPENDS FistfulOfProps ${hunter_files} ${CMAKE_CURRENT_BINARY_DIR}/packed-pictures.done VERBATIM)
add_custom_target(hunter_pictures ALL DEPENDS ${CMAKE_CURRENT_BINARY_DIR}/hunter-pictures.done)
add_dependencies(hunter_pictures packed_pictures)

# Works out the light of each map. Only again when something changes that the light depends on, such as the map
# itself or one of these shaders.
set(light_shaders ${shader_dir}/bake.metal ${shader_dir}/common.h ${PROJECT_SOURCE_DIR}/game/render/gpu_types.h ${PROJECT_SOURCE_DIR}/game/render/shading.h
  ${PROJECT_SOURCE_DIR}/game/core/shader_compat.h)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${light_shaders})
set(light_hashes)
foreach(shader ${light_shaders})
  file(SHA256 ${shader} hash)
  string(APPEND light_hashes ${hash})
endforeach()
string(SHA256 light_hash "${light_hashes}")
set_source_files_properties(metal/light_file.mm PROPERTIES COMPILE_DEFINITIONS PH_LIGHT_SHADERS="${light_hash}")
file(GLOB map_files CONFIGURE_DEPENDS ${PROJECT_SOURCE_DIR}/content/maps/*/map.*)
add_custom_command(OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/packed-light.done
  COMMAND FistfulOfProps --pack-light ${PROJECT_SOURCE_DIR}/content ${CMAKE_CURRENT_BINARY_DIR}/packed-light
  COMMAND ${CMAKE_COMMAND} -E touch ${CMAKE_CURRENT_BINARY_DIR}/packed-light.done
  DEPENDS FistfulOfProps ${map_files} ${CMAKE_CURRENT_BINARY_DIR}/packed-pictures.done VERBATIM)
if(can_draw)
  set(always ALL)
endif()
add_custom_target(packed_light ${always} DEPENDS ${CMAKE_CURRENT_BINARY_DIR}/packed-light.done)
add_dependencies(packed_light packed_pictures)

# Sends real key, mouse and resize events through the window. Opens it for a moment.
add_test(NAME mac_input COMMAND FistfulOfProps --input-test)

# Clicks through the menus into a real match, moves about and leaves. Opens the window for about 15 seconds.
add_test(NAME mac_play COMMAND FistfulOfProps --play-test)

# Starts the game with the studio's film and waits for the menu, and once more with a key that skips the film.
add_test(NAME mac_opening COMMAND FistfulOfProps --opening-test --opening first)
add_test(NAME mac_opening_skipped COMMAND FistfulOfProps --opening-test skip --opening first)

# Builds every shader as the app does when it starts, to see that they fit the code that draws with them.
add_test(NAME mac_shaders COMMAND FistfulOfProps --shader-check)
set_tests_properties(mac_shaders PROPERTIES SKIP_RETURN_CODE 77)

# Draws the screen for choosing a Hunter with each of them on it.
add_test(NAME mac_hunters COMMAND FistfulOfProps --hunters-check)
add_test(NAME mac_skins COMMAND FistfulOfProps --skins-check)
set_tests_properties(mac_hunters mac_skins PROPERTIES SKIP_RETURN_CODE 77)

# Draws a few plain shapes at each time of day and compares their colours with the approved art book.
add_test(NAME mac_light COMMAND FistfulOfProps --light-check)

# Looks around the plaza for patches that came out black.
add_test(NAME mac_plaza COMMAND FistfulOfProps --plaza-check)

# Draws the plaza with each of the graphics settings, to see that they do what they say.
add_test(NAME mac_settings COMMAND FistfulOfProps --settings-check)

# Chooses other Hunters and weapons in the menus, some of them quickly one after the other, and one that is not there.
add_test(NAME mac_menus COMMAND FistfulOfProps --menus-check)

# Goes from the menus into a match and back twice, and fails if the game takes more memory than its budget.
add_test(NAME mac_memory COMMAND FistfulOfProps --memory-check)

set_tests_properties(mac_input mac_play mac_opening mac_opening_skipped mac_light mac_plaza mac_settings mac_menus mac_memory PROPERTIES TIMEOUT 300)
set_tests_properties(mac_input mac_play mac_opening mac_opening_skipped PROPERTIES RUN_SERIAL TRUE)  # They play in real time.
if(NOT can_draw)
  set_tests_properties(mac_input mac_play mac_opening mac_opening_skipped mac_light mac_plaza mac_settings mac_menus mac_memory PROPERTIES DISABLED TRUE)  # ctest lists them as not run.
endif()

# Opens the sound output for a moment, in silence, and checks its pace.
add_executable(sound_output_test audio/sound_output_test.mm audio/sound_output.mm)
target_include_directories(sound_output_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_options(sound_output_test PRIVATE -fobjc-arc)
target_link_libraries(sound_output_test PRIVATE game "-framework AVFAudio" "-framework AudioToolbox" "-framework CoreAudio" "-framework Foundation")
add_test(NAME mac_sound COMMAND sound_output_test)
set_tests_properties(mac_sound PROPERTIES RUN_SERIAL TRUE)  # A busy machine falls behind the pace it measures.

# Has the Mac's voice read a few lines, in silence.
add_executable(system_voice_test audio/system_voice_test.mm audio/system_voice.mm)
target_include_directories(system_voice_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_options(system_voice_test PRIVATE -fobjc-arc)
target_link_libraries(system_voice_test PRIVATE game "-framework AVFAudio" "-framework Foundation")
add_test(NAME mac_voice COMMAND system_voice_test)
set_tests_properties(mac_voice PROPERTIES SKIP_RETURN_CODE 77 TIMEOUT 400)

# Sends requests to a small server of its own.
add_executable(http_post_test online/http_post_test.mm online/http_post.mm)
target_include_directories(http_post_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_options(http_post_test PRIVATE -fobjc-arc)
target_link_libraries(http_post_test PRIVATE network "-framework Foundation")
add_test(NAME mac_http COMMAND http_post_test)

# Makes the copy of the game that players get, changes things in it, and sees whether the copy notices.
find_program(PYTHON3 python3)
add_test(NAME mac_players_copy COMMAND ${CMAKE_CURRENT_SOURCE_DIR}/app/players_copy_test.sh ${PYTHON3} ${PROJECT_SOURCE_DIR}/tools/players_copy.py "$<TARGET_BUNDLE_DIR:FistfulOfProps>" ${CMAKE_CURRENT_BINARY_DIR}/players-copy-test)
set_tests_properties(mac_players_copy PROPERTIES TIMEOUT 600)
if(NOT can_draw)
  set_tests_properties(mac_players_copy PROPERTIES DISABLED TRUE)  # Without the light of the maps there is nothing to give to players.
endif()

# Paints finishes on the graphics chip and compares them with what the same rules give on the processor.
add_executable(finish_painter_test metal/finish_painter_test.mm metal/finish_painter.mm metal/pictures.mm metal/scene_images.mm ${metallib})
target_include_directories(finish_painter_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_options(finish_painter_test PRIVATE -fobjc-arc)
target_link_libraries(finish_painter_test PRIVATE game ate "-framework CoreGraphics" "-framework Foundation" "-framework ImageIO" "-framework Metal" "-framework MetalKit"
  "-framework UniformTypeIdentifiers" compression)
add_test(NAME mac_finishes COMMAND finish_painter_test ${metallib} ${PROJECT_SOURCE_DIR}/content)
set_tests_properties(mac_finishes PROPERTIES SKIP_RETURN_CODE 77)
