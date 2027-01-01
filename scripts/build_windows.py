"""Build the Win64 DLLs and both 1C editions in a new directory outside the sources."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from prepare_bsp_diagnostics import (
    ENABLED, MARKER, MODULES, NATIVE, PIN, SOURCE, SYNTHETIC, TEMPLATES, prepare, template, verify,
)

ROOT = SOURCE.parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*cmd, timeout=600):
    subprocess.run(cmd, check=True, timeout=timeout)


def build_native(out, sdk, deps):
    products = {}
    for name in NATIVE:
        build = out / "native" / name
        options = [f"-DONEC_NATIVE_SDK_DIR={sdk.as_posix()}"]
        if deps and name in ("MCPHttpTransport", "RegexHelper", "ScreenCapture", "SyntaxHelpReader"):
            options.append(f"-DTOOLKIT_DEPS_DIR={deps.as_posix()}")
        run("cmake", "-G", "Ninja", "-S", ROOT / "native_components" / name, "-B", build,
            "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded", *options)
        run("cmake", "--build", build, "--parallel", "4")
        dll = build / (name + ".dll")
        data = dll.read_bytes()
        offset = int.from_bytes(data[60:64], "little")
        if data[:2] != b"MZ" or data[offset:offset+6] != b"PE\0\0\x64\x86":
            raise ValueError(f"Expected x64 module: {name}")
        run(build / "native_smoke.exe", dll, name, timeout=30)
        if name == "RegexHelper":
            run("ctest", "--test-dir", build, "--no-tests=error", "--output-on-failure",
                "--repeat", "until-fail:10")
        products[name] = dll
    return products


def designer(exe, out, tag, *args):
    log = out / (tag + ".log")
    result = out / (tag + ".rc")
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow = subprocess.SW_HIDE
    proc = subprocess.run([exe, *args, "/DisableStartupDialogs", "/DisableStartupMessages",
                           "/Out", log, "/DumpResult", result], startupinfo=info, timeout=240)
    if proc.returncode or not result.is_file() or result.read_text("utf-8-sig").strip() != "0":
        raise RuntimeError(f"Designer failed: {tag}. See {log}")


def build_epf(exe, out, ib, name, xml):
    target = out / (name + ".epf")
    designer(exe, out, name, "DESIGNER", "/F", ib, "/LoadExternalDataProcessorOrReportFromFiles",
             xml, target)
    if not target.is_file() or not target.stat().st_size:
        raise RuntimeError(f"Missing product: {name}")
    return target


def assemble(out, products, expected):
    classic = out / "classic"
    shutil.copytree(SOURCE, classic)
    for name in TEMPLATES:
        path = template(classic, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as target:
            target.write(products[name].read_bytes())
    form = classic / MODULES[1]
    raw = form.read_bytes()
    if raw.count(PIN) != 1:
        raise ValueError("Expected one transport pin placeholder")
    form.write_bytes(raw.replace(PIN, base64.b64encode(bytes.fromhex(expected["MCPHttpTransport"]))))
    verify(classic, expected)
    return classic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", required=True, type=Path, help="Local VNCOMPS directory")
    parser.add_argument("--designer", required=True, type=Path, help="1cv8.exe")
    parser.add_argument("--deps", type=Path, help="Offline dependency directory")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if os.name != "nt" or not shutil.which("cl"):
        parser.error("Use an MSVC x64 developer prompt on Windows")
    if ROOT == out or ROOT in out.parents or out.exists():
        parser.error("Choose a new directory outside the source tree")
    sdk = args.sdk.resolve(strict=True)
    if sdk.is_relative_to(ROOT):
        parser.error("Use an external SDK")
    exe = args.designer.resolve(strict=True)
    deps = args.deps.resolve(strict=True) if args.deps else None
    out.mkdir(parents=True)
    products = build_native(out, sdk, deps)
    expected = {key: digest(value) for key, value in products.items()}
    ib = out / "build-ib"
    designer(exe, out, "create", "CREATEINFOBASE", f"File='{ib}';")
    if not (ib / "1Cv8.1CD").is_file():
        raise RuntimeError("Missing new build database")
    products["MCPToolkitLauncher"] = build_epf(
        exe, out, ib, "MCPToolkitLauncher", ROOT / "1c/MCPToolkitLauncher/MCPToolkitLauncher.xml")
    expected["MCPToolkitLauncher"] = digest(products["MCPToolkitLauncher"])
    classic = assemble(out, products, expected)
    (out / "templates.json").write_text(json.dumps(expected, indent=2), "utf-8")
    bsp_xml = prepare(classic, out / "bsp", expected=expected)
    results = {}
    for name, xml in (("MCPToolkit", classic / "MCPToolkit.xml"), ("MCPToolkit-BSP", bsp_xml)):
        verify(xml.parent, expected)
        epf = build_epf(exe, out, ib, name, xml)
        exported = out / ("check-" + name)
        exported.mkdir()
        designer(exe, out, "check-" + name, "DESIGNER", "/F", ib,
                 "/DumpExternalDataProcessorOrReportToFiles", exported / "MCPToolkit.xml", epf)
        verify(exported, expected)
        marker = ENABLED if name.endswith("-BSP") else MARKER
        for relative in MODULES:
            module = (exported / relative).read_bytes()
            if module.count(marker) != 1 or module.count(b"BSP_DIAGNOSTICS_BUILD") != 1:
                raise ValueError(f"Wrong profile in {name}")
        if (exported / MODULES[1]).read_bytes().count(SYNTHETIC) != 1:
            raise ValueError("Unexpected synthetic binding")
        results[epf.name] = digest(epf)
    (out / "success.json").write_text(json.dumps(results, indent=2), "utf-8")
    print("Both EPFs verified:", out)


if __name__ == "__main__":
    main()
