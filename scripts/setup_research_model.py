"""Install verified MiniLM weights for local research search."""
import hashlib
import shutil
import tarfile
import tempfile
from pathlib import Path

import httpx

from app.config import settings
from app.services.research_index import MODEL_FILES, encoder

URL = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"
ARCHIVE = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"


def main():
    root = Path(settings.RESEARCH_MODEL_DIR)
    target = root / "onnx"
    if not target.exists():
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            archive = Path(tmp) / "download"
            with httpx.stream("GET", URL, timeout=180) as response, archive.open("wb") as stream:
                response.raise_for_status()
                for chunk in response.iter_bytes():
                    stream.write(chunk)
                    if stream.tell() > 90_000_000:
                        raise ValueError("Model archive too large")
            with archive.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != ARCHIVE:
                    raise ValueError("Model archive checksum mismatch")
            folder = Path(tmp) / "onnx"
            folder.mkdir()
            with tarfile.open(archive) as bundle:
                for member in bundle:
                    name = Path(member.name).name
                    if member.isfile() and name in MODEL_FILES:
                        with (folder / name).open("xb") as output:
                            shutil.copyfileobj(bundle.extractfile(member), output)
            encoder(tmp)
            folder.rename(target)
    print("Verified", encoder(str(root)).name)


if __name__ == "__main__":
    main()
