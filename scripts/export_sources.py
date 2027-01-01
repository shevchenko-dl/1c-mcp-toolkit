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


def export(destination):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args])
    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Commit tracked changes first")
    commit = git("rev-parse", "HEAD").decode().strip()
    src = io.BytesIO(git("archive", "--format=zip", commit))
    output = io.BytesIO()
    with ZipFile(src) as original, ZipFile(output, "w") as archive:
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
