#pragma once

#include <string>

namespace stargame {

constexpr int ERR_CONFIG_FILE_MISSING = 2001;
constexpr int ERR_CONFIG_JSON_SYNTAX = 2002;
constexpr int ERR_INVALID_RENDER_BACKEND = 2003;

struct LauncherConfig {
    std::string render_backend = "dx11";
    std::string game_exe_path;
    std::string cdn_mirror = "https://cdn.stargame.example.com";
    bool enable_anticheat = true;
};

class ConfigManager {
public:
    bool LoadFromFile(const std::string& path, LauncherConfig& out_config);

private:
    bool ValidateRenderBackend(const std::string& path, const std::string& val);
};

}  // namespace stargame
