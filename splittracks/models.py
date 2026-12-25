"""Known official model assets; no arbitrary model URLs or checkpoints."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import tempfile
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, build_opener


@dataclass(frozen=True)
class ModelSpec:
    id: str
    stems: tuple[str, ...]
    config_filename: str
    config_bytes: bytes
    config_sha256: str
    weight_filename: str
    weight_url: str
    weight_sha256: str


# Original Demucs v4 repository: demucs/remote/htdemucs.yaml and files.txt.
# SHA-256 values independently published in audio-separator v0.49.2:
# audio_separator/model-checksums.json. This is the official four-source model
# for a first local benchmark, not a claim that other community weights are licensed.
BASELINE = ModelSpec(
    id="htdemucs-4",
    stems=("vocals", "drums", "bass", "other"),
    config_filename="htdemucs.yaml",
    config_bytes=b"models: ['955717e8']\n",
    config_sha256="239c445d0b14454d541ad8bd9bb271c9e536d267e8a4625208744cbb2e7bb66c",
    weight_filename="955717e8-8726e21a.th",
    weight_url="https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/955717e8-8726e21a.th",
    weight_sha256="8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4",
)
MAX_MODEL_BYTES = 500_000_000


def verify_hash(path: Path, expected: str) -> None:
    if path.is_symlink():
        raise ValueError(f"Model asset may not be a symlink: {path.name}")
    if not path.is_file():
        raise FileNotFoundError(f"Missing model asset: {path.name}; run prepare-model first")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise ValueError(f"Model checksum mismatch: {path.name}; no model was loaded")


def verify_model_files(cache: Path) -> None:
    verify_hash(cache / BASELINE.config_filename, BASELINE.config_sha256)
    verify_hash(cache / BASELINE.weight_filename, BASELINE.weight_sha256)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("The fixed official model URL unexpectedly redirected; reverify the source")


def prepare_model(cache: Path) -> None:
    """Explicit acquisition of only the verified original model assets.

    No media is downloaded; the fixed model weight URL is not user input.
    Existing files are never silently replaced.
    """
    cache.mkdir(parents=True, exist_ok=True)
    config, checkpoint = cache / BASELINE.config_filename, cache / BASELINE.weight_filename
    if config.exists() or config.is_symlink():
        verify_hash(config, BASELINE.config_sha256)
    else:
        if hashlib.sha256(BASELINE.config_bytes).hexdigest() != BASELINE.config_sha256:
            raise ValueError("Built-in model configuration failed its checksum")
        with config.open("xb") as stream:
            stream.write(BASELINE.config_bytes)
    if checkpoint.exists() or checkpoint.is_symlink():
        verify_hash(checkpoint, BASELINE.weight_sha256)
        return
    url = urlparse(BASELINE.weight_url)
    if url.scheme != "https" or url.hostname != "dl.fbaipublicfiles.com":
        raise ValueError("Invalid model asset origin")
    opener = build_opener(NoRedirect())
    with tempfile.TemporaryDirectory(prefix=".download-", dir=cache) as tmp:
        partial = Path(tmp) / BASELINE.weight_filename
        total = 0
        with opener.open(BASELINE.weight_url, timeout=30) as response, partial.open("xb") as output:
            while chunk := response.read(1024 * 1024):
                total += len(chunk)
                if total > MAX_MODEL_BYTES:
                    raise ValueError("Checkpoint exceeds the allowed size")
                output.write(chunk)
        verify_hash(partial, BASELINE.weight_sha256)
        # Publish only a verified complete file, exclusively. Windows NTFS
        # and ordinary Linux/macOS local volumes support same-volume hard links.
        # If the filesystem lacks hard-link support, fail clearly; never leave
        # a partial checkpoint or overwrite an independently installed model.
        try:
            os.link(partial, checkpoint)
        except FileExistsError:
            verify_hash(checkpoint, BASELINE.weight_sha256)
    verify_model_files(cache)
