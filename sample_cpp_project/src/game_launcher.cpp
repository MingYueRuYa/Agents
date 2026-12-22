#include "game_launcher.h"
#include "logger.h"

#ifdef _WIN32
#include <windows.h>
#endif

namespace stargame {

bool GameLauncher::WaitForAntiCheatIpc(const std::string& pipe_name) {
    LOG_INFO("Launcher", "AntiCheat service ping OK, opening IPC pipe %s", pipe_name.c_str());
    LOG_INFO("Launcher", "Waiting for AntiCheat IPC handshake ready signal...");

#ifdef _WIN32
    // BUG: Calls WaitForSingleObject with INFINITE timeout and no retry/abort path.
    // If a stale StarAntiCheatSvc process holds an orphaned named pipe or fails to
    // signal ipc_ready_event_, the launcher blocks forever with NO ERROR log emitted.
    HANDLE evt = static_cast<HANDLE>(ipc_ready_event_);
    if (evt != nullptr) {
        DWORD wait_res = WaitForSingleObject(evt, INFINITE);
        if (wait_res != WAIT_OBJECT_0) {
            LOG_ERROR("Launcher", "AntiCheat IPC wait failed, wait_res=%lu", wait_res);
            return false;
        }
    }
#endif

    LOG_INFO("Launcher", "AntiCheat IPC handshake completed, starting game process...");
    return true;
}

bool GameLauncher::LaunchGameProcess(const std::string& exe_path) {
    LOG_INFO("Launcher", "Launching game executable: %s", exe_path.c_str());

#ifdef _WIN32
    std::wstring wexe(exe_path.begin(), exe_path.end());
    STARTUPINFOW si{};
    si.cb = sizeof(si);
    PROCESS_INFORMATION pi{};

    BOOL ok = CreateProcessW(
        wexe.c_str(),
        nullptr,
        nullptr,
        nullptr,
        FALSE,
        0,
        nullptr,
        nullptr,
        &si,
        &pi
    );

    if (!ok) {
        DWORD err = GetLastError();
        LOG_ERROR("Launcher", "CreateProcessW failed for %s, win32_err=%lu",
                  exe_path.c_str(), err);
        if (err == ERROR_ACCESS_DENIED) {
            // win32_err=5 (ERROR_ACCESS_DENIED): commonly caused by antivirus/EDR quarantine
            // or missing administrator/ACL execution permission on StarGameClient.exe.
            LOG_WARN("Launcher", "Hint: Access denied may indicate security software blocking execution");
        } else if (err == ERROR_FILE_NOT_FOUND) {
            // win32_err=2 (ERROR_FILE_NOT_FOUND): binary missing or deleted during update.
            LOG_WARN("Launcher", "Hint: Game executable not found at target path");
        }
        return false;
    }

    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
#endif

    LOG_INFO("Launcher", "Game process started successfully");
    return true;
}

}  // namespace stargame
