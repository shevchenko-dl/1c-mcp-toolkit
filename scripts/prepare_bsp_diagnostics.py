"""Prepare a separate BSP diagnostics source tree for Designer. No EPF is overwritten."""
import argparse
import shutil
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "1c" / "MCPToolkit"
MODULES = (
    "MCPToolkit/Ext/ObjectModule.bsl",
    "MCPToolkit/Forms/Форма/Ext/Form/Module.bsl",
)
MARKER = "Возврат Ложь; // BSP_DIAGNOSTICS_BUILD".encode()
ENABLED = "Возврат Истина; // BSP_DIAGNOSTICS_BUILD".encode()


def prepare(source: Path, destination: Path) -> Path:
    source, destination = source.resolve(), destination.resolve()
    if destination.exists() or source in destination.parents:
        raise ValueError("Use a new directory outside the source tree")
    # Publish only a complete pair. A partial build must never be used for registration.
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "src"
        shutil.copytree(source, stage)
        for relative in MODULES:
            module = stage / relative
            data = module.read_bytes()
            if data.count(MARKER) != 1 or data.count(b"BSP_DIAGNOSTICS_BUILD") != 1:
                raise ValueError(f"Unexpected build marker in {relative}")
            module.write_bytes(data.replace(MARKER, ENABLED))
        if not (stage / "MCPToolkit.xml").is_file():
            raise ValueError("Missing MCPToolkit.xml")
        stage.rename(destination)
    return destination / "MCPToolkit.xml"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    print(prepare(SOURCE, parser.parse_args().destination))
