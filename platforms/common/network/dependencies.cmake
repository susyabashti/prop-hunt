# netcode: encrypted connections over UDP. BSD licence. Two C files, so they are built here directly.
include(FetchContent)
FetchContent_Declare(netcode
  URL https://codeload.github.com/mas-bandwidth/netcode/tar.gz/refs/tags/v1.5.1
  URL_HASH SHA256=95d167676f50e647560a1589c67532729ef14f423a646b46bbf7b928230eb3c9
  DOWNLOAD_NAME netcode-1.5.1.tar.gz
  SOURCE_SUBDIR not-used
  SYSTEM)
FetchContent_MakeAvailable(netcode)
expect_licence(netcode.txt ${netcode_SOURCE_DIR}/LICENCE)
add_library(netcode STATIC ${netcode_SOURCE_DIR}/netcode.c ${netcode_SOURCE_DIR}/sodium/sodium.c)
target_include_directories(netcode SYSTEM PUBLIC ${netcode_SOURCE_DIR} ${netcode_SOURCE_DIR}/sodium)
target_compile_options(netcode PRIVATE -w)
target_compile_definitions(netcode PUBLIC $<IF:$<CONFIG:Debug>,NETCODE_DEBUG,NETCODE_RELEASE>)
