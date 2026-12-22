cmake_minimum_required(VERSION 3.20)
project(StarGameLauncher LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_executable(StarGameLauncher
    src/main.cpp
    src/config_manager.cpp
    src/patch_verifier.cpp
    src/render_init.cpp
    src/game_launcher.cpp
)

target_include_directories(StarGameLauncher PRIVATE include)

if(WIN32)
    target_link_libraries(StarGameLauncher PRIVATE d3d11 dxgi)
endif()
