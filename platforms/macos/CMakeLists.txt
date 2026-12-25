# The native Mac app.
set(shader_dir ${CMAKE_CURRENT_SOURCE_DIR}/metal/shaders)
file(GLOB shader_headers CONFIGURE_DEPENDS ${shader_dir}/*.h)
set(airs)
foreach(name surface screen bake bend ui)
  set(air ${CMAKE_CURRENT_BINARY_DIR}/${name}.air)
  add_custom_command(
    OUTPUT ${air}
    COMMAND xcrun metal -std=metal3.2 -mmacosx-version-min=${CMAKE_OSX_DEPLOYMENT_TARGET} -O2 -Wall -gline-tables-only -frecord-sources
            -I ${PROJECT_SOURCE_DIR}/game -I ${shader_dir} -c ${shader_dir}/${name}.metal -o ${air}
    DEPENDS ${shader_dir}/${name}.metal ${shader_headers} ${PROJECT_SOURCE_DIR}/game/render/gpu_types.h ${PROJECT_SOURCE_DIR}/game/render/ui_types.h
            ${PROJECT_SOURCE_DIR}/game/render/shading.h ${PROJECT_SOURCE_DIR}/game/core/shader_compat.h
    VERBATIM)
  list(APPEND airs ${air})
endforeach()
set(metallib ${CMAKE_CURRENT_BINARY_DIR}/shaders.metallib)
add_custom_command(OUTPUT ${metallib} COMMAND xcrun metal -frecord-sources -o ${metallib} ${airs} DEPENDS ${airs} VERBATIM)
set_source_files_properties(${metallib} ${UI_ATLAS} PROPERTIES MACOSX_PACKAGE_LOCATION Resources GENERATED TRUE)

file(GLOB ui_pictures CONFIGURE_DEPENDS ${PROJECT_SOURCE_DIR}/content/ui/pictures/*.png ${PROJECT_SOURCE_DIR}/content/ui/pictures/*.jpg
  ${PROJECT_SOURCE_DIR}/content/ui/pictures/*.webp)
set_source_files_properties(${ui_pictures} PROPERTIES MACOSX_PACKAGE_LOCATION Resources/pictures)

add_executable(FistfulOfProps MACOSX_BUNDLE app/main.mm app/game_window.mm app/input.mm app/interface_host.mm app/match_pictures.mm app/offscreen.mm metal/pictures.mm metal/renderer.mm
  metal/ui_renderer.mm ${metallib} ${UI_ATLAS} ${ui_pictures})
add_dependencies(FistfulOfProps ui_atlas_file)
target_include_directories(FistfulOfProps PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_options(FistfulOfProps PRIVATE -fobjc-arc)
target_link_libraries(FistfulOfProps PRIVATE game "-framework AppKit" "-framework Metal" "-framework QuartzCore"
  ate "-framework GameController" "-framework ImageIO" "-framework MetalKit" "-framework UniformTypeIdentifiers")
set_target_properties(FistfulOfProps PROPERTIES
  OUTPUT_NAME "A Fistful of Props"
  MACOSX_BUNDLE_INFO_PLIST ${CMAKE_CURRENT_SOURCE_DIR}/Info.plist.in)

# The app reads maps and props from inside itself. While developing, that is a link to the repo's own folder.
add_custom_command(TARGET FistfulOfProps POST_BUILD COMMAND ${CMAKE_COMMAND} -E create_symlink
  ${PROJECT_SOURCE_DIR}/content "$<TARGET_BUNDLE_CONTENT_DIR:FistfulOfProps>/Resources/content"
  COMMAND ${CMAKE_COMMAND} -E create_symlink ${CMAKE_CURRENT_BINARY_DIR}/packed-pictures "$<TARGET_BUNDLE_CONTENT_DIR:FistfulOfProps>/Resources/packed-pictures" VERBATIM)

# Compresses the models' pictures. Only new ones are done, so this is slow the first time only.
file(GLOB_RECURSE models CONFIGURE_DEPENDS ${PROJECT_SOURCE_DIR}/content/*.glb)
add_custom_command(OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/packed-pictures.done
  COMMAND FistfulOfProps --pack-pictures ${PROJECT_SOURCE_DIR}/content ${CMAKE_CURRENT_BINARY_DIR}/packed-pictures
  COMMAND ${CMAKE_COMMAND} -E touch ${CMAKE_CURRENT_BINARY_DIR}/packed-pictures.done
  DEPENDS ${models} metal/pictures.mm VERBATIM)
add_custom_target(packed_pictures ALL DEPENDS ${CMAKE_CURRENT_BINARY_DIR}/packed-pictures.done)
add_dependencies(packed_pictures FistfulOfProps)

# Sends real key, mouse and resize events through the window. Opens it for a moment.
add_test(NAME mac_input COMMAND FistfulOfProps --input-test)

# Draws a few plain shapes at each time of day and compares their colours with the approved art book.
add_test(NAME mac_light COMMAND FistfulOfProps --light-check)

# Looks around the plaza for patches that came out black.
add_test(NAME mac_plaza COMMAND FistfulOfProps --plaza-check)

# Opens the sound output for a moment, in silence, and checks its pace.
add_executable(sound_output_test audio/sound_output_test.mm audio/sound_output.mm)
target_include_directories(sound_output_test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_options(sound_output_test PRIVATE -fobjc-arc)
target_link_libraries(sound_output_test PRIVATE game "-framework AVFAudio" "-framework AudioToolbox" "-framework CoreAudio" "-framework Foundation")
add_test(NAME mac_sound COMMAND sound_output_test)
