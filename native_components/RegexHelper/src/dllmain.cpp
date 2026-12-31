#include "component.h"
#include <new>

#ifdef REGEXHELPER_GNU_WIN64
#define REGEX_API extern "C" __declspec(dllexport)
#else
#define REGEX_API extern "C"
#endif

#ifdef _WINDOWS
#include <windows.h>

BOOL APIENTRY DllMain(HMODULE /*hModule*/, DWORD ul_reason_for_call, LPVOID /*lpReserved*/) {
    switch (ul_reason_for_call) {
        case DLL_PROCESS_ATTACH:
        case DLL_THREAD_ATTACH:
        case DLL_THREAD_DETACH:
        case DLL_PROCESS_DETACH:
            break;
    }
    return TRUE;
}
#endif

static const WCHAR_T kClassName[] =
#ifdef _WINDOWS
    L"RegexHelper";
#else
    { 'R','e','g','e','x','H','e','l','p','e','r', 0 };
#endif

static AppCapabilities g_capabilities = eAppCapabilitiesInvalid;

REGEX_API const WCHAR_T* GetClassNames() {
    return kClassName;
}

REGEX_API long GetClassObject(const WCHAR_T* /*wsName*/, IComponentBase** pIntf) {
    if (!pIntf) return 0;
    *pIntf = new (std::nothrow) regex_helper::RegexHelperComponent();
    return (*pIntf) ? 1 : 0;
}

REGEX_API long DestroyObject(IComponentBase** pIntf) {
    if (!pIntf || !*pIntf) return -1;
    delete static_cast<regex_helper::RegexHelperComponent*>(*pIntf);
    *pIntf = nullptr;
    return 0;
}

REGEX_API AppCapabilities SetPlatformCapabilities(const AppCapabilities capabilities) {
    g_capabilities = capabilities;
    return eAppCapabilitiesLast;
}
