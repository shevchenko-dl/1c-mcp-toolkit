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

static std::u16string field(const std::u16string& value) {
    auto count = std::to_string(value.size());
    return std::u16string(count.begin(), count.end()) + u":" + value;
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
    CHECK(create(u"RegexHelper", &api) && api && api->setMemManager(&memory));
    long packed = api->FindMethod(u"FindMatchesPackedV1");
    CHECK(packed >= 0 && api->GetNParams(packed) == 2 && api->HasRetVal(packed));
    CHECK(api->FindMethod(u"FindMatchesInTexts") == 0);
    std::u16string output;
    auto call = [&](std::u16string rules, std::u16string texts) {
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
    const std::u16string id = u"12345678-1234-1234-1234-123456789abc";
    const std::u16string header = u"T1:" + field(id);
    const std::u16string rule = u"R1:1:3:abc3:TAG";
    const std::u16string valid = header + u"1:3:abc";
    CHECK(call(rule, header + u"3:" + field(u"\U0001F600:\x1f" u"abc") + field(u"none") + field(u"abc")));
    CHECK(output == u"[1,\"" + id + u"\",3,[[0,[{\"match\":\"abc\",\"start\":4,\"length\":3,\"category\":\"TAG\"}]],"
                    u"[2,[{\"match\":\"abc\",\"start\":0,\"length\":3,\"category\":\"TAG\"}]]],2]");
    CHECK(call(rule, header + u"1:1:x") && output == u"[1,\"" + id + u"\",1,[],0]");
    CHECK(call(u"R1:1:1:.3:TAG", header + u"1:1:\x1f") && output.find(u"\\u001f") != output.npos);
    CHECK(call(u"R1:1:1:^3:TAG", header + u"1:" + field(u"\U0001F600")) && output.find(u"[],0]") != output.npos);
    for (auto bad : {u"", u"R2:1:3:abc3:TAG", u"R1:0:", u"R1:1:1:(3:TAG", u"R1:1:3:abc0:",
                     u"R1:1:3:abc3:TAG!", u"R1:1:3:abc3:TA", u"R1:2:3:abc3:TAG"})
        CHECK(!call(bad, valid) && output.empty());
    for (auto bad : {u"", u"-1:", u"01:1:a", u"0:", u"1:0:", u"1:1:ab", u"1:3:ab", u"1:1:x1:y",
                     u"2:3:abc", u"1000001:1:a", u"1:9999999999999999:a"})
        CHECK(!call(rule, header + bad) && output.empty());
    CHECK(!call(rule, u"T2:" + field(id) + u"1:3:abc"));
    CHECK(!call(rule, header + u"1:1:" + char16_t(0xD800)));
    CHECK(!call(rule, header + u"1:1:" + char16_t(0xDC00)));
    CHECK(!call(rule, header + u"1:1:" + char16_t(0)));
    CHECK(call(rule, valid) && output.find(u"abc") != output.npos);
    api->Done();
    CHECK(destroy(&api) == 0 && !api);
    FreeLibrary(dll);
    std::cout << "Packed V1 NativeAPI checks passed\n";
    return 0;
}
