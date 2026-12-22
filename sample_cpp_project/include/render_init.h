#pragma once

#include <string>

namespace stargame {

class RenderInit {
public:
    bool ProbeGraphicsDevice(const std::string& backend);
};

}  // namespace stargame
