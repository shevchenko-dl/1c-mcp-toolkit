"""Build the Windows x64 NativeAPI DLL with Zig 0.13.0 using a pinned PCRE2 source archive."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parent
SHA256 = "8d28d7f2c3b970c3a4bf3776bcbb5adfc923183ce74bc8df1ebaad8c1985bd07"
UNITS = """
auto_possess chartables chkdint compile compile_class config context convert dfa_match error
extuni find_bracket jit_compile maketables match match_data newline ord2utf pattern_info
script_run serialize string_utils study substitute substring tables ucd valid_utf xclass
""".split()


def windows_interfaces(work):
    # The GNU ABI has two virtual destructor entries. The 1C Windows host expects
    # one slot. Generate declarations only in the temporary build tree, keep the
    # SDK unchanged and delete via the concrete type in DestroyObject.
    include = work / "include"
    include.mkdir()
    for name in ("ComponentBase.h", "IMemoryManager.h"):
        text = (ROOT / "include" / name).read_bytes()
        for cls in ("IInitDoneBase", "ILanguageExtenderBase", "LocaleBase", "IComponentBase",
                    "IMemoryManager"):
            if (cls == "IMemoryManager") != (name == "IMemoryManager.h"):
                continue
            start = text.index(b"virtual ~" + cls.encode() + b"()")
            end = text.index(b"}", start) + 1
            if text[start:end].split(b")")[1].strip() != b"{}":
                raise ValueError(f"Unexpected destructor in {name}")
            slot = b"" if cls == "IComponentBase" else b"virtual void ReservedDtorSlot() {}"
            text = text[:start] + slot + text[end:]
        (include / name).write_bytes(text)


def build(zig, archive, work):
    if subprocess.check_output([zig, "version"], text=True).strip() != "0.13.0":
        raise ValueError("Expected Zig 0.13.0")
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Unexpected PCRE2 archive")
    with tarfile.open(archive, "r:gz") as src:
        src.extractall(work, members=(f for f in src if f.name.startswith("pcre2-10.46/src/")),
                       filter="data")
    pcre = work / "pcre2-10.46/src"
    for name in ("config.h", "pcre2.h", "pcre2_chartables.c"):
        suffix = ".dist" if name.endswith(".c") else ".generic"
        shutil.copyfile(pcre / (name + suffix), pcre / name)
    windows_interfaces(work)
    flags = ["-DPCRE2_STATIC", "-DPCRE2_CODE_UNIT_WIDTH=16", "-DNDEBUG", "-I" + str(pcre)]
    subprocess.run([zig, "build-lib", "-target", "x86_64-windows-gnu", "-O", "ReleaseFast",
                    "-lc", "-DHAVE_CONFIG_H", "-DHAVE_MEMMOVE", "-DHAVE_STDINT_H", "-DHAVE_STDLIB_H",
                    "-DSUPPORT_PCRE2_16", "-DSUPPORT_UNICODE", *flags,
                    *[pcre / f"pcre2_{unit}.c" for unit in UNITS],
                    "-femit-bin=pc.lib", "-fno-compiler-rt"], cwd=work, check=True)
    subprocess.run([zig, "c++", "-target", "x86_64-windows-gnu", "-std=c++17", "-D_WINDOWS",
                    "-DNOMINMAX", "-DREGEXHELPER_GNU_WIN64", "-Iinclude", "-I" + str(ROOT / "include"),
                    "-shared", "-O2", "-s", *flags, ROOT / "src/component.cpp", ROOT / "src/dllmain.cpp",
                    "pc.lib", "-o", "RegexHelper.dll"], cwd=work, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zig", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file")
    with tempfile.TemporaryDirectory(dir=args.output.resolve().parent) as tmp:
        build(args.zig.resolve(strict=True), args.archive.resolve(strict=True), Path(tmp))
        with args.output.open("xb") as dest:
            dest.write((Path(tmp) / "RegexHelper.dll").read_bytes())
    print(hashlib.sha256(args.output.read_bytes()).hexdigest())
