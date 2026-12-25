"""Standalone EXR -> 16-bit sRGB PNG extraction CLI for the WinUI Image Extractor.

Bridged from the WinUI app via subprocess (the native port of the PySide6
Image Extractor engine, which uses OpenEXR + numpy).

Usage:
    py extract_exr.py <input_folder> <output_root>

Stdout protocol (one line per event, flushed):
    OUTPUT <batch_dir>          created batch directory for the extracted PNGs
    PROGRESS <i>/<total> <name> per-file progress
    OK <name>                   file extracted
    FAILED <name>: <error>      file failed
    NOFILES                     no .exr files in the input folder
    DONE                        all files processed

Requires: pip install OpenEXR numpy
"""

import struct
import sys
import zlib
from pathlib import Path


def list_exr_files(folder):
    """All .exr files (any letter case) directly inside folder, sorted by name."""
    folder = Path(folder)
    try:
        return sorted(
            (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".exr"),
            key=lambda p: p.name.lower(),
        )
    except Exception:
        return []


def next_batch_dir(root):
    """IMG_outputs\\# — # is one higher than the highest existing batch number."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    highest = 0
    for child in root.iterdir():
        if child.is_dir() and child.name.isdigit():
            highest = max(highest, int(child.name))
    batch = root / str(highest + 1)
    batch.mkdir(parents=True, exist_ok=True)
    return batch


def _build_srgb_lut():
    """Precompute a 4096-entry linear->sRGB lookup table (float32)."""
    import numpy as np

    x = np.linspace(0.0, 1.0, 4096, dtype=np.float32)
    return np.where(
        x <= 0.0031308,
        x * 12.92,
        1.055 * np.power(x, 1.0 / 2.4) - 0.055,
    ).astype(np.float32)


_SRGB_LUT = _build_srgb_lut()


def _write_png_16bit(path, pixels):
    """Write a 16-bit RGB or RGBA PNG manually using struct + zlib.

    pixels: numpy uint16 array of shape (height, width, 3) or (height, width, 4).
    PNG stores 16-bit samples in big-endian byte order.
    """
    import numpy as np

    h, w, channels = pixels.shape
    color_type = 6 if channels == 4 else 2  # 6=RGBA, 2=RGB

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return c

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, color_type, 0, 0, 0))

    be = pixels.astype(">u2")
    row_bytes = w * channels * 2
    buf = np.zeros((h, 1 + row_bytes), dtype=np.uint8)  # filter byte = 0
    buf[:, 1:] = np.frombuffer(be.tobytes(), dtype=np.uint8).reshape(h, row_bytes)
    raw = buf.tobytes()

    idat = chunk(b"IDAT", zlib.compress(raw, 6))
    iend = chunk(b"IEND", b"")

    with open(path, "wb") as f:
        f.write(sig + ihdr + idat + iend)


def extract_exr_file(src, dst):
    """Convert one .exr to a 16-bit sRGB PNG using OpenEXR + numpy.

    Handles RGB and RGBA (straight alpha) channel layouts — CorridorKey
    exports Straight FG with an alpha channel. Applies linear->sRGB transform
    to color channels only; alpha is scaled linearly. Returns (True, "") on
    success, (False, error_message) on failure.
    """
    try:
        import numpy as np
        import OpenEXR

        with OpenEXR.File(str(src)) as exr:
            channels = exr.channels()
            channel_names = list(channels.keys())

            color = None
            alpha = None

            if "RGBA" in channels:
                rgba = channels["RGBA"].pixels
                color = rgba[..., :3]
                alpha = rgba[..., 3:4]
            elif "RGB" in channels:
                color = channels["RGB"].pixels
                if "A" in channels:
                    alpha = channels["A"].pixels
                    if alpha.ndim == 2:
                        alpha = alpha[..., np.newaxis]
            elif all(c in channels for c in ("R", "G", "B")):
                color = np.stack(
                    [channels[c].pixels for c in ("R", "G", "B")], axis=-1
                )
                if "A" in channels:
                    alpha = channels["A"].pixels
                    if alpha.ndim == 2:
                        alpha = alpha[..., np.newaxis]
            else:
                return False, f"No RGB channels found. Available channels: {channel_names}"

        if color is None:
            return False, f"Could not extract color channels. Available: {channel_names}"

        if color.ndim == 2:
            color = np.stack([color] * 3, axis=-1)

        # Linear -> sRGB via the precomputed LUT (color channels only).
        color = np.clip(color.astype(np.float32), 0.0, 1.0)
        lut_idx = (color * 4095.0).astype(np.int32)
        color = _SRGB_LUT[lut_idx]
        color_16 = (color * 65535.0).astype(np.uint16)

        if alpha is not None:
            # Alpha: straight (unpremultiplied), no sRGB transform needed.
            alpha = np.clip(alpha.astype(np.float32), 0.0, 1.0)
            alpha_16 = (alpha * 65535.0).astype(np.uint16)
            output = np.concatenate([color_16, alpha_16], axis=-1)
        else:
            output = color_16

        _write_png_16bit(str(dst), output)
        if not Path(dst).exists():
            return False, "PNG writer produced no output file"
        return True, ""
    except ImportError as exc:
        return False, f"Missing dependency: {exc}. Install with: pip install OpenEXR numpy"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def main():
    if len(sys.argv) < 3:
        print("usage: py extract_exr.py <input_folder> <output_root>", flush=True)
        return 2

    src_folder = Path(sys.argv[1])
    out_root = Path(sys.argv[2])
    files = list_exr_files(src_folder)
    if not files:
        print("NOFILES", flush=True)
        return 2

    batch = next_batch_dir(out_root)
    print(f"OUTPUT {batch}", flush=True)
    total = len(files)
    for idx, src in enumerate(files, 1):
        dst = batch / (src.stem + ".png")
        ok, err = extract_exr_file(src, dst)
        print(f"PROGRESS {idx}/{total} {src.name}", flush=True)
        if ok:
            print(f"OK {src.name}", flush=True)
        else:
            print(f"FAILED {src.name}: {err}", flush=True)
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
