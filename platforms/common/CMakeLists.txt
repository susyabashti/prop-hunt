# What every platform shares but that has to call the operating system.
include(network/dependencies.cmake)
add_library(network STATIC
  network/account.cpp
  network/invite.cpp
  network/lobby_service.cpp
  network/services.cpp
  network/socket_link.cpp)
target_include_directories(network PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
target_link_libraries(network PUBLIC game PRIVATE netcode)

add_executable(network_tests tests/network_tests.cpp)
target_link_libraries(network_tests PRIVATE network)
add_test(NAME network COMMAND network_tests)

# Friends who meet through the lobby service. Its own tests run them, because it is written in Go: see services/lobby.
add_executable(lobby_players tests/lobby_players.cpp)
target_link_libraries(lobby_players PRIVATE network)
