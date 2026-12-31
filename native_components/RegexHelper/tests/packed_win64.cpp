// Load a trusted Win64 RegexHelper by absolute path and exercise its real NativeAPI entry points.
#include "ComponentBase.h"
#include "IMemoryManager.h"
#include <cstdlib>
#include <iostream>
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

static std::wstring field(const std::wstring& value) {
    return std::to_wstring(value.size()) + L":" + value;
}

#define CHECK(c) do { if (!(c)) { std::cerr << "Failure at line " << __LINE__ << '\n'; return 1; } } while (false)

int wmain(int argc, wchar_t** argv) {
    CHECK(argc == 2);
    HMODULE dll = LoadLibraryExW(argv[1], nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32 | LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR);
    CHECK(dll);
    auto create = reinterpret_cast<GetClassObjectPtr>(GetProcAddress(dll, "GetClassObject"));
    auto destroy = reinterpret_cast<DestroyObjectPtr>(GetProcAddress(dll, "DestroyObject"));
    CHECK(create && destroy);
    IComponentBase* api = nullptr;
    Memory memory;
    CHECK(create(L"RegexHelper", &api) && api && api->setMemManager(&memory));
    long packed = api->FindMethod(L"FindMatchesPackedV1");
    CHECK(packed >= 0 && api->GetNParams(packed) == 2 && api->HasRetVal(packed));
    CHECK(api->FindMethod(L"FindMatchesInTexts") == 0);
    std::wstring output;
    auto call = [&](std::wstring rules, std::wstring texts) {
        output.clear();
        tVariant args[2]{}, ret{};
        args[0].vt = args[1].vt = VTYPE_PWSTR;
        args[0].pwstrVal = rules.data();
        args[0].wstrLen = static_cast<uint32_t>(rules.size());
        args[1].pwstrVal = texts.data();
        args[1].wstrLen = static_cast<uint32_t>(texts.size());
        bool ok = api->CallAsFunc(packed, &ret, args, 2);
        if (ret.vt == VTYPE_PWSTR && ret.pwstrVal) {
            output.assign(ret.pwstrVal, ret.wstrLen);
            void* p = ret.pwstrVal;
            memory.FreeMemory(&p);
        }
        return ok;
    };
    const std::wstring id = L"12345678-1234-1234-1234-123456789abc";
    const std::wstring header = L"T1:" + field(id);
    const std::wstring rule = L"R1:1:3:abc3:TAG";
    const std::wstring valid = header + L"1:3:abc";
    CHECK(call(rule, header + L"3:" + field(L"\U0001F600:\x1f" L"abc") + field(L"none") + field(L"abc")));
    CHECK(output == L"[1,\"" + id + L"\",3,[[0,[{\"match\":\"abc\",\"start\":4,\"length\":3,\"category\":\"TAG\"}]],"
                    L"[2,[{\"match\":\"abc\",\"start\":0,\"length\":3,\"category\":\"TAG\"}]]],2]");
    CHECK(call(rule, header + L"1:1:x") && output == L"[1,\"" + id + L"\",1,[],0]");
    CHECK(call(L"R1:1:1:.3:TAG", header + L"1:1:\x1f") && output.find(L"\\u001f") != output.npos);
    CHECK(call(L"R1:1:1:^3:TAG", header + L"1:" + field(L"\U0001F600")) && output.find(L"[],0]") != output.npos);
    for (auto bad : {L"", L"R2:1:3:abc3:TAG", L"R1:0:", L"R1:1:1:(3:TAG", L"R1:1:3:abc0:",
                     L"R1:1:3:abc3:TAG!", L"R1:1:3:abc3:TA", L"R1:2:3:abc3:TAG"})
        CHECK(!call(bad, valid) && output.empty());
    for (auto bad : {L"", L"-1:", L"01:1:a", L"0:", L"1:0:", L"1:1:ab", L"1:3:ab", L"1:1:x1:y",
                     L"2:3:abc", L"1000001:1:a", L"1:9999999999999999:a"})
        CHECK(!call(rule, header + bad) && output.empty());
    CHECK(!call(rule, L"T2:" + field(id) + L"1:3:abc"));
    CHECK(!call(rule, header + L"1:1:" + wchar_t(0xD800)));
    CHECK(!call(rule, header + L"1:1:" + wchar_t(0xDC00)));
    CHECK(!call(rule, header + L"1:1:" + wchar_t(0)));
    CHECK(call(rule, valid) && output.find(L"abc") != output.npos);
    api->Done();
    CHECK(destroy(&api) == 0 && !api);
    FreeLibrary(dll);
    std::cout << "Packed V1 NativeAPI checks passed\n";
    return 0;
}
