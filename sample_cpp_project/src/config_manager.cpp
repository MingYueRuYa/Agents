#include "config_manager.h"
#include "logger.h"

#include <fstream>
#include <sstream>

namespace stargame {

namespace {

std::string ExtractJsonField(const std::string& content, const std::string& key) {
    const std::string token = "\"" + key + "\"";
    auto pos = content.find(token);
    if (pos == std::string::npos) {
        return "";
    }
    auto colon = content.find(':', pos + token.size());
    auto first_quote = content.find('"', colon + 1);
    auto second_quote = content.find('"', first_quote + 1);
    if (first_quote == std::string::npos || second_quote == std::string::npos) {
        return "";
    }
    return content.substr(first_quote + 1, second_quote - first_quote - 1);
}

}  // namespace

bool ConfigManager::ValidateRenderBackend(const std::string& path, const std::string& val) {
    // Since Launcher v2.4, dx9_legacy was removed; only dx11 and dx12 are supported.
    if (val == "dx11" || val == "dx12") {
        return true;
    }
    const std::string key = "render_backend";
    LOG_ERROR("Config", "Failed to parse config key '%s' in %s, raw_value='%s', err_code=%d",
              key.c_str(), path.c_str(), val.c_str(), ERR_INVALID_RENDER_BACKEND);
    return false;
}

bool ConfigManager::LoadFromFile(const std::string& path, LauncherConfig& out_config) {
    LOG_INFO("Config", "Loading config file: %s", path.c_str());

    std::ifstream ifs(path);
    if (!ifs.is_open()) {
        LOG_ERROR("Config", "Cannot open config file: %s, err_code=%d",
                  path.c_str(), ERR_CONFIG_FILE_MISSING);
        return false;
    }

    std::ostringstream buffer;
    buffer << ifs.rdbuf();
    const std::string content = buffer.str();
    if (content.empty()) {
        LOG_ERROR("Config", "Config file is empty: %s, err_code=%d",
                  path.c_str(), ERR_CONFIG_JSON_SYNTAX);
        return false;
    }

    const std::string backend = ExtractJsonField(content, "render_backend");
    if (!ValidateRenderBackend(path, backend)) {
        return false;
    }
    out_config.render_backend = backend;

    const std::string exe = ExtractJsonField(content, "game_exe_path");
    out_config.game_exe_path = exe.empty()
        ? "C:\\Program Files\\StarGame\\Binaries\\Win64\\StarGameClient.exe"
        : exe;

    LOG_INFO("Config", "Config loaded successfully, render_backend=%s", out_config.render_backend.c_str());
    return true;
}

}  // namespace stargame
