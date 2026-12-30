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


SYNTHETIC = 'Возврат ""; // BSP_SYNTHETIC_IB'.encode()


def synthetic_binding(directory: Path) -> bytes:
    """Bind the lab-only option to one local Windows file IB. No wildcard or URL."""
    path = directory.resolve(strict=True)
    if (len(path.drive) != 2 or not (path / "1Cv8.1CD").is_file()
            or any(c in str(path) for c in '";\r\n')):
        raise ValueError("Expected a local Windows file IB with a simple path")
    return f'Возврат "{path}"; // BSP_SYNTHETIC_IB'.encode()


def prepare(source: Path, destination: Path, *, synthetic_ib: Path = None) -> Path:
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
        form = stage / MODULES[1]
        data = form.read_bytes()
        if data.count(SYNTHETIC) != 1 or data.count(b"BSP_SYNTHETIC_IB") != 1:
            raise ValueError("Unexpected synthetic IB marker")
        if synthetic_ib is not None:
            form.write_bytes(data.replace(SYNTHETIC, synthetic_binding(synthetic_ib)))
        if not (stage / "MCPToolkit.xml").is_file():
            raise ValueError("Missing MCPToolkit.xml")
        stage.rename(destination)
    return destination / "MCPToolkit.xml"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--synthetic-ib", type=Path,
                        help="Allow explicit unmasked sessions ONLY for this synthetic file IB")
    args = parser.parse_args()
    print(prepare(SOURCE, args.destination, synthetic_ib=args.synthetic_ib))
