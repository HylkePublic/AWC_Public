"""Voice Isolator helper: separate vocals from background music with Demucs.

Usage: py tools/separate_vocals.py <input> <output> [fast|balanced|high]
Writes the isolated vocal stem to <output>. Quality presets trade speed for
fewer artifacts: fast = htdemucs shifts=1 overlap=0.25, balanced = htdemucs
shifts=2 overlap=0.5, high = htdemucs_ft shifts=2 overlap=0.5. Models
download on first use into the torch cache; runs on CUDA when available.
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile

# Windows pipes default to cp1252; paths or tool output containing characters
# outside it (e.g. em-dashes in filenames) crash print() with UnicodeEncodeError.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    if len(sys.argv) not in (3, 4):
        print("usage: separate_vocals.py <input> <output> [fast|balanced|high]")
        return 2
    input_path, output_path = sys.argv[1], sys.argv[2]
    quality = sys.argv[3].lower() if len(sys.argv) > 3 else "fast"
    presets = {
        "fast": ("htdemucs", 1, 0.25),
        "balanced": ("htdemucs", 2, 0.5),
        "high": ("htdemucs_ft", 2, 0.5),
    }
    if quality not in presets:
        print(f"unknown quality '{quality}' (fast|balanced|high)")
        return 2
    model, shifts, overlap = presets[quality]
    if not os.path.isfile(input_path):
        print(f"input not found: {input_path}")
        return 1

    try:
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        device = "cpu"
    print(f"device: {device}")
    print(f"quality: {quality} (model {model}, shifts {shifts}, overlap {overlap})")

    work = tempfile.mkdtemp(prefix="awc_sep_")
    try:
        cmd = [
            sys.executable, "-m", "demucs",
            "-n", model,
            "--two-stems=vocals",
            "--shifts", str(shifts),
            "--overlap", str(overlap),
            "-d", device,
            "-o", work,
            input_path,
        ]
        print("running demucs (first run downloads the model)...")
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        result = subprocess.run(cmd, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", env=env)
        if result.returncode != 0:
            print("demucs failed:")
            print((result.stderr or result.stdout)[-1500:])
            return 1

        matches = glob.glob(os.path.join(work, "*", "*", "vocals.wav"))
        if not matches:
            print("demucs produced no vocals stem")
            print((result.stderr or result.stdout)[-1500:])
            return 1
        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        shutil.copyfile(matches[0], output_path)
        print(f"saved vocals: {output_path}")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
