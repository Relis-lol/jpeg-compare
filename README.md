# JPEG Compare

A small, standalone Windows app that checks whether two JPEG files are **100% bit-identical** — no cloud, no Docker, no external services. Useful for anyone verifying a (lossless) compression, conversion, or backup pipeline: is the restored file really the exact original, or did even a single bit change somewhere?

![Screenshot](docs/screenshot_en.png)

## Why

The classic way to check this on Linux is:

```bash
md5sum original.jpg
# ... compress/decompress ...
md5sum restored.jpg
```

If the hashes match, the round-trip was lossless. This app does exactly that, with a GUI, drag & drop, and no terminal required.

## How it works

The verdict is **not** based on a hash comparison — it's based on a direct **byte-by-byte / bit-by-bit comparison** of the raw file. That's the actual ground truth: a hash comparison always carries a (however astronomically small) theoretical collision probability; a direct bit comparison does not.

1. Both files are read in chunks and XORed byte by byte.
2. Every differing bit is counted (byte-wise popcount).
3. MD5 and SHA-256 hashes are computed and shown as well — as an additional, independent fingerprint (e.g. for logs/documentation).
4. If the files differ in length, that's reported as a length mismatch; the common range is still compared exactly.
5. The JPEG is additionally decoded and pixel-compared (count of differing colour-channel values, average/maximum deviation on a 0–255 scale) — useful to gauge *how visually different* two images are, even when the raw bytes aren't identical.

**Result:**

- ✅ **Identical** — 0 differing bits across the entire file, hashes match too.
- ❌ **Not identical** — exact count/percentage of differing bits, offset of the first difference, plus the pixel diff.

## Structure

The whole app is a single file, [`jpeg_compare.py`](jpeg_compare.py):

| Part | Purpose |
|---|---|
| `hashes_of_file()` | MD5 + SHA-256 over the file (chunked, for large files) |
| `exact_bit_diff()` | Byte-by-byte XOR comparison with a popcount lookup table → exact bit deviation, offset of the first difference |
| `DropSlot` | UI building block: drag & drop area, file picker, thumbnail preview |
| `App` | Main window: two `DropSlot`s, compare button, result panel |

**Tech stack:**

- [tkinter](https://docs.python.org/3/library/tkinter.html) — GUI (Python standard library)
- [tkinterdnd2](https://github.com/pmgagne/tkinterdnd2) — real drag & drop of files into the window
- [Pillow](https://python-pillow.org/) — JPEG decoding, thumbnails, pixel comparison
- [PyInstaller](https://pyinstaller.org/) — builds a single, standalone `.exe` (no Python installation required on the user's machine)

## Download

Grab a build from [Releases](../../releases), or build it yourself (see below). No installation, no dependencies.

## Usage

1. Drag & drop Image A and Image B into the window, or pick them with "Choose file...".
2. Click "Compare".
3. Read the result: green = bit-identical, red = details on the deviation.

## Build it yourself

```bash
pip install pillow tkinterdnd2 pyinstaller
python -m PyInstaller --onefile --windowed --name "JPEG-Compare" --collect-all tkinterdnd2 jpeg_compare.py
```

The finished `.exe` ends up in `dist/`.

### Run directly with Python

```bash
pip install pillow tkinterdnd2
python jpeg_compare.py
```

## License

[MIT](LICENSE)
