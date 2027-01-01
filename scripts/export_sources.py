"""Write a source-only ZIP from the committed Git tree, without history or local files."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"addindefbase.h", "componentbase.h", "imemorymanager.h", "com.h", "types.h"}
TEXT_TEMPLATES = {"MarkdownViewer", "НастройкиRegexПоУмолчанию", "НастройкиТочнойАнонимизацииПоУмолчанию"}
TEXT_EXTENSIONS = {".bat", ".bsl", ".c", ".cmake", ".cpp", ".csv", ".def", ".h", ".hpp",
                   ".linux", ".md", ".py", ".sh", ".txt", ".xml", ".yml"}


def check(path, data):
    name = PurePosixPath(path)
    if name.is_absolute() or ".." in name.parts or "\\" in path or name.name.lower() in HEADERS:
        raise ValueError(f"Forbidden path: {path}")
    if b"\0" in data or data.startswith((b"MZ", b"PK\x03\x04", b"\x7fELF")):
        raise ValueError(f"Binary data: {path}")
    if name.suffix == ".bin":
        if path not in {f"1c/MCPToolkit/MCPToolkit/Templates/{n}/Ext/Template.bin" for n in TEXT_TEMPLATES}:
            raise ValueError(f"Unexpected template: {path}")
        text = data.decode("utf-8-sig")
        if "MarkdownViewer" in path:
            if not text.startswith("<!DOCTYPE html"):
                raise ValueError("Unexpected MarkdownViewer")
        else:
            json.loads(text)
    elif name.suffix not in TEXT_EXTENSIONS and name.name not in {
            ".gitkeep", ".gitignore", ".dockerignore", "Dockerfile", "LICENSE"}:
        raise ValueError(f"Unreviewed source type: {path}")


JSON_NOTICE_SHA256 = "fd2c95a7f6945f42f681940089976c7f835cb81fb1c8ce6e4ea80844775ddfdd"


def verify_notices(files):
    """Reject incomplete exports. Hashes detect drift, not the identity of the publisher."""
    required = {"LICENSE", "THIRD_PARTY_NOTICES.md", "native_components/RegexHelper/win64/THIRD_PARTY_NOTICES.txt"}
    required.update("LICENSES/" + name + ".txt" for name in (
        "1C-JSON", "Abseil-Apache-2.0", "Hedley-CC0-1.0", "cpp-httplib", "ctoon",
        "miniz", "nlohmann-json", "ordered-map", "yyjson"))
    manifest = files.get("LICENSES/SHA256SUMS.txt", b"").decode("ascii").splitlines()
    for line in manifest:
        digest, name = line.split("  ", 1)
        data = files.get(name, b"").replace(b"\r\n", b"\n")
        if name not in required or not data or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"License manifest mismatch: {name}")
        required.remove(name)
    if required:
        raise ValueError("Missing license entries: " + ", ".join(sorted(required)))
    count = 0
    for name, data in files.items():
        if not name.endswith(".bsl"):
            continue
        source = data.decode("utf-8-sig")
        if "Функция jsonПрочитатьИнициализация".casefold() in source.casefold():
            header = "\n".join(source.splitlines()[:26]).encode()
            if hashlib.sha256(header).hexdigest() != JSON_NOTICE_SHA256:
                raise ValueError(f"Missing 1C:JSON notice: {name}")
            count += 1
    if count != 4:
        raise ValueError("Review updated 1C:JSON inventory")


def export(destination):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args])
    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Commit tracked changes first")
    commit = git("rev-parse", "HEAD").decode().strip()
    src = io.BytesIO(git("archive", "--format=zip", commit))
    output = io.BytesIO()
    with ZipFile(src) as original, ZipFile(output, "w") as archive:
        verify_notices({name: original.read(name) for name in original.namelist()
                        if name.endswith((".bsl", ".txt", "THIRD_PARTY_NOTICES.md")) or name == "LICENSE"})
        for entry in sorted(original.infolist(), key=lambda item: item.filename):
            if entry.is_dir():
                continue
            if (entry.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("Symlinks are not supported")
            data = original.read(entry)
            check(entry.filename, data)
            fixed = ZipInfo(entry.filename)
            fixed.external_attr = entry.external_attr
            archive.writestr(fixed, data, compress_type=ZIP_DEFLATED)
    with destination.open("xb") as stream:
        stream.write(output.getvalue())
    print(commit, hashlib.sha256(output.getvalue()).hexdigest(), destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    export(parser.parse_args().destination)
