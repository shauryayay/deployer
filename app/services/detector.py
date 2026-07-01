import struct
import zipfile
from pathlib import Path

from app.models import Framework

MAGIC_BYTES = {
    b"\x80\x02": Framework.SKLEARN,       # pickle protocol 2
    b"\x80\x03": Framework.SKLEARN,       # pickle protocol 3
    b"\x80\x04": Framework.SKLEARN,       # pickle protocol 4
    b"\x80\x05": Framework.SKLEARN,       # pickle protocol 5
}

EXTENSION_MAP = {
    ".pkl": Framework.SKLEARN,
    ".joblib": Framework.SKLEARN,
    ".pt": Framework.PYTORCH,
    ".pth": Framework.PYTORCH,
    ".h5": Framework.TENSORFLOW,
    ".keras": Framework.TENSORFLOW,
}


def detect_framework(file_path: Path) -> Framework:
    """Detect ML framework from the model file using extension + magic bytes."""
    suffix = file_path.suffix.lower()

    if suffix in EXTENSION_MAP:
        return EXTENSION_MAP[suffix]

    if _is_pytorch_zip(file_path):
        return Framework.PYTORCH

    if _is_hdf5(file_path):
        return Framework.TENSORFLOW

    header = file_path.read_bytes()[:2]
    if header in MAGIC_BYTES:
        return MAGIC_BYTES[header]

    raise ValueError(
        f"Cannot detect framework for '{file_path.name}'. "
        f"Supported extensions: {', '.join(EXTENSION_MAP.keys())}"
    )


def _is_pytorch_zip(file_path: Path) -> bool:
    """PyTorch models saved with torch.save are ZIP archives containing data.pkl."""
    try:
        with zipfile.ZipFile(file_path, "r") as zf:
            return any("data.pkl" in name for name in zf.namelist())
    except (zipfile.BadZipFile, OSError):
        return False


def _is_hdf5(file_path: Path) -> bool:
    """HDF5 files (TensorFlow/Keras) start with the magic bytes \\x89HDF\\r\\n."""
    try:
        header = file_path.read_bytes()[:8]
        return header[:4] == b"\x89HDF"
    except OSError:
        return False
