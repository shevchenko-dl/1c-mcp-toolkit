from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from scripts.export_sources import check, HEADERS, ROOT


class SourceTest(unittest.TestCase):
    def test_denied(self):
        for path in [*HEADERS, "build/MCP.epf", "sdk/ComponentBase.h", "a.dll",
                     "native/RegexHelper.bin", "../file.h", "VNCOMPS.zip"]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                check(path, b"text")
        for data in (b"MZ", b"x\x00y", b"PK\x03\x04"):
            with self.assertRaises(ValueError):
                check("form.bsl", data)

    def test_text_templates(self):
        templates = list((ROOT / "1c").rglob("Template.bin"))
        self.assertEqual(len(templates), 3)
        for path in templates:
            check(path.relative_to(ROOT).as_posix(), path.read_bytes())

    @unittest.skipUnless(shutil.which("cmake"), "requires CMake")
    def test_sdk_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            module = ROOT / "native_components/OnecSdk.cmake"
            (src / "CMakeLists.txt").write_text(
                'cmake_minimum_required(VERSION 3.16)\nproject(probe NONE)\n'
                f'include("{module.as_posix()}")\n', encoding="utf-8")
            inc = src / "external/include"
            inc.mkdir(parents=True)
            for index, message in enumerate(("Missing VNCOMPS", "Unsupported Native API", "Local SDK shadow")):
                if index == 1:
                    (inc / "AddInDefBase.h").write_text("wrong")
                if index == 2:
                    (src / "src").mkdir()
                    (src / "src/AddInDefBase.h").touch()
                result = subprocess.run(
                    ["cmake", "-S", src, "-B", src / str(index),
                     "-DONEC_NATIVE_SDK_DIR=" + inc.parent.as_posix()],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message.encode(), result.stdout)
