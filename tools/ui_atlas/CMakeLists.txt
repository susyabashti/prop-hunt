# Builds the letters and icons for the interface from content/ui/fonts and art/screens/icons.
# The result lands in the build folder, never in the repository.
add_executable(ui_atlas main.cpp font_file.cpp svg_file.cpp outline.cpp)
target_include_directories(ui_atlas PRIVATE ${PROJECT_SOURCE_DIR}/game)
target_compile_options(ui_atlas PRIVATE -O2)

file(GLOB sources CONFIGURE_DEPENDS ${PROJECT_SOURCE_DIR}/content/ui/fonts/*.ttf ${PROJECT_SOURCE_DIR}/art/screens/icons/*.svg)
set(UI_ATLAS ${CMAKE_CURRENT_BINARY_DIR}/ui.atlas)
add_custom_command(OUTPUT ${UI_ATLAS}
  COMMAND ui_atlas ${PROJECT_SOURCE_DIR}/content/ui/fonts ${PROJECT_SOURCE_DIR}/art/screens/icons ${UI_ATLAS}
  DEPENDS ui_atlas ${sources} VERBATIM)
add_custom_target(ui_atlas_file DEPENDS ${UI_ATLAS})
set(UI_ATLAS ${UI_ATLAS} PARENT_SCOPE)
