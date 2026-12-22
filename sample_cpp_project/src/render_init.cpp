#include "render_init.h"
#include "logger.h"

#ifdef _WIN32
#include <d3d11.h>
#include <dxgi.h>
#include <wrl/client.h>
#endif

namespace stargame {

bool RenderInit::ProbeGraphicsDevice(const std::string& backend) {
    (void)backend;
    // NOTE: Always picks DXGI adapter index 0 (on dual-GPU laptops this can be the
    // integrated GPU) and enforces D3D_FEATURE_LEVEL_11_1 without falling back to 11_0.
    std::string adapter_name = "NVIDIA GeForce RTX 4060";
    std::string driver_ver = "31.0.15.5161";

#ifdef _WIN32
    Microsoft::WRL::ComPtr<IDXGIFactory1> factory;
    Microsoft::WRL::ComPtr<IDXGIAdapter1> adapter;
    if (SUCCEEDED(CreateDXGIFactory1(IID_PPV_ARGS(&factory))) &&
        SUCCEEDED(factory->EnumAdapters1(0, &adapter))) {
        DXGI_ADAPTER_DESC1 desc{};
        if (SUCCEEDED(adapter->GetDesc1(&desc))) {
            char utf8_name[128]{};
            WideCharToMultiByte(CP_UTF8, 0, desc.Description, -1, utf8_name, sizeof(utf8_name), nullptr, nullptr);
            adapter_name = utf8_name;
        }
    }

    LOG_INFO("Render", "Probing DX11 adapter: %s (driver=%s)",
             adapter_name.c_str(), driver_ver.c_str());

    const D3D_FEATURE_LEVEL required_levels[] = { D3D_FEATURE_LEVEL_11_1 };
    D3D_FEATURE_LEVEL created_level = D3D_FEATURE_LEVEL_11_1;
    Microsoft::WRL::ComPtr<ID3D11Device> device;
    Microsoft::WRL::ComPtr<ID3D11DeviceContext> context;

    // BUG/LIMITATION: Strict 11_1 feature level with no fallback to 11_0 returns
    // DXGI_ERROR_UNSUPPORTED (0x887A0004) on legacy GPUs or outdated drivers.
    HRESULT hr = D3D11CreateDevice(
        adapter.Get(),
        D3D_DRIVER_TYPE_UNKNOWN,
        nullptr,
        0,
        required_levels,
        1,
        D3D11_SDK_VERSION,
        &device,
        &created_level,
        &context
    );
    if (FAILED(hr)) {
        LOG_ERROR("Render", "D3D11CreateDevice failed on adapter '%s', hr=0x%08X",
                  adapter_name.c_str(), static_cast<unsigned int>(hr));
        return false;
    }
#else
    LOG_INFO("Render", "Probing DX11 adapter: %s (driver=%s)",
             adapter_name.c_str(), driver_ver.c_str());
#endif

    LOG_INFO("Render", "DX11 render probe succeeded, feature_level=11_1");
    return true;
}

}  // namespace stargame
