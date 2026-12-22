#pragma once

#include <string>
#include <vector>

namespace stargame {

constexpr int ERR_MISSING_DLL = 3001;
constexpr int ERR_PAK_CHECKSUM_MISMATCH = 3002;

class PatchVerifier {
public:
    bool VerifyAll(const std::string& install_dir);

private:
    bool CheckRuntimeDll(const std::string& dll_name);
    int VerifyPakFiles(const std::string& pak_dir);
};

}  // namespace stargame
