"""Exercise the pinned Windows x64 module in ten independent processes."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build_zig_win64 import windows_interfaces

EXPECTED = "f1445687e8769e8cea5ac9796c3845fd9352d505ec2056b58450f0d75448753d"


def test_module(zig, work):
    data = (ROOT / "win64/RegexHelper.bin").read_bytes()
    if hashlib.sha256(data).hexdigest() != EXPECTED:
        raise ValueError("Unexpected RegexHelper module")
    if subprocess.check_output([zig, "version"], text=True).strip() != "0.13.0":
        raise ValueError("Expected Zig 0.13.0")
    windows_interfaces(work)
    dll = work / "RegexHelper.dll"
    dll.write_bytes(data)
    host = work / "test.exe"
    subprocess.run([zig, "c++", "-target", "x86_64-windows-gnu", "-std=c++17",
                    "-D_WINDOWS", "-DNOMINMAX", "-municode", "-Iinclude",
                    "-I" + str(ROOT / "include"), "-O2", "-s",
                    ROOT / "tests/packed_win64.cpp", "-o", host], cwd=work, check=True)
    for _ in range(10):
        subprocess.run([host, dll], cwd=work, timeout=30, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zig", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        test_module(args.zig.resolve(strict=True), Path(tmp))
