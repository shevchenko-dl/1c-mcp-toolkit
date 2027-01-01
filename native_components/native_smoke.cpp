// Check the public Native API of a locally built module, without a 1C session.
#include "ComponentBase.h"
#include "IMemoryManager.h"
#include <cstdlib>
#include <string>

struct Memory final : IMemoryManager {
    bool ADDIN_API AllocMemory(void** ptr, unsigned long bytes) override {
        *ptr = std::malloc(bytes);
        return *ptr != nullptr;
    }
    void ADDIN_API FreeMemory(void** ptr) override {
        std::free(*ptr);
        *ptr = nullptr;
    }
};

int wmain(int argc, wchar_t** argv) {
    if (argc != 3) return 1;
    auto dll = LoadLibraryExW(argv[1], nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32 | LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR);
    if (!dll) return 2;
    auto create = reinterpret_cast<GetClassObjectPtr>(GetProcAddress(dll, "GetClassObject"));
    auto destroy = reinterpret_cast<DestroyObjectPtr>(GetProcAddress(dll, "DestroyObject"));
    auto names = reinterpret_cast<const WCHAR_T* (*)()>(GetProcAddress(dll, "GetClassNames"));
    if (!create || !destroy || !names || !GetProcAddress(dll, "SetPlatformCapabilities")) return 3;
    std::wstring name(argv[2]);
    std::u16string expected(name.begin(), name.end());
    if (!names() || expected != names()) return 4;
    Memory memory;
    IComponentBase* api = nullptr;
    if (!create(expected.c_str(), &api) || !api || !api->setMemManager(&memory)) return 5;
    api->SetUserInterfaceLanguageCode(u"ru");
    WCHAR_T* extension = nullptr;
    if (!api->RegisterExtensionAs(&extension) || !extension || expected != extension) return 6;
    void* buffer = extension;
    memory.FreeMemory(&buffer);
    if (api->GetNMethods() < 1) return 7;
    api->Done();
    if (destroy(&api) != 0 || api) return 8;
    return FreeLibrary(dll) ? 0 : 9;
}
