"""Reassemble the model files stored in parts in the GitHub repository."""
import hashlib
from pathlib import Path
import shutil
import tempfile


def prepare_models(model_dir):
    checksums = {}
    manifest = model_dir / "SHA256SUMS.txt"
    for line in manifest.read_text(encoding="utf-8").splitlines():
        checksum, name = line.split(maxsplit=1)
        checksums[name] = checksum

    for name, checksum in checksums.items():
        target = model_dir / name
        if target.is_file():
            with target.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() == checksum:
                    continue

        parts = sorted((model_dir / "parts").glob(f"{name}.[0-9][0-9][0-9]"))
        if not parts:
            raise OSError(f"{name}: verified weights or their parts are missing.")

        assembled = None
        try:
            with tempfile.NamedTemporaryFile(dir=model_dir, delete=False) as output:
                assembled = Path(output.name)
                for part in parts:
                    with part.open("rb") as stream:
                        shutil.copyfileobj(stream, output)
            with assembled.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != checksum:
                    raise OSError(f"{name}: assembled weights failed SHA-256 verification.")
            assembled.replace(target)
            print(f"Prepared {name}")
        finally:
            if assembled is not None:
                assembled.unlink(missing_ok=True)


if __name__ == "__main__":
    prepare_models(Path(__file__).resolve().parent / "models")
