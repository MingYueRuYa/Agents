#include "config_manager.h"
#include "game_launcher.h"
#include "logger.h"
#include "patch_verifier.h"
#include "render_init.h"

namespace {

constexpr const char* kLauncherVersion = "2.4.1";

int AbortStartup(const char* stage, int exit_code) {
    LOG_ERROR("Main", "Startup aborted at stage=%s, exit_code=%d", stage, exit_code);
    return exit_code;
}

}  // namespace

int main() {
    using namespace stargame;

    LOG_INFO("Main", "Launcher starting, version=%s", kLauncherVersion);

    ConfigManager config_mgr;
    LauncherConfig config;
    const std::string config_path = "C:\\Users\\Player\\AppData\\Local\\StarGame\\launcher.json";
    if (!config_mgr.LoadFromFile(config_path, config)) {
        return AbortStartup("LOAD_CONFIG", 102);
    }

    PatchVerifier verifier;
    if (!verifier.VerifyAll("C:\\Program Files\\StarGame")) {
        return AbortStartup("PATCH_VERIFY", 104);
    }

    RenderInit render_init;
    if (!render_init.ProbeGraphicsDevice(config.render_backend)) {
        return AbortStartup("RENDER_PROBE", 105);
    }

    GameLauncher launcher;
    if (config.enable_anticheat) {
        if (!launcher.WaitForAntiCheatIpc("\\\\.\\pipe\\StarGame_AC_IPC")) {
            return AbortStartup("ANTICHEAT_IPC", 107);
        }
    }

    if (!launcher.LaunchGameProcess(config.game_exe_path)) {
        return AbortStartup("LAUNCH_GAME", 109);
    }

    LOG_INFO("Main", "Launcher handoff finished cleanly");
    return 0;
}
