#pragma once

#include <string>

namespace stargame {

class GameLauncher {
public:
    bool WaitForAntiCheatIpc(const std::string& pipe_name);
    bool LaunchGameProcess(const std::string& exe_path);

private:
#ifdef _WIN32
    void* ipc_ready_event_ = nullptr;
#endif
};

}  // namespace stargame
