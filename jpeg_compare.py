"""JPEG Compare - checks two JPEG files for bit-level identity.

Standalone Windows app (built as a single .exe via PyInstaller), no external
tools or Docker containers required.
"""
import hashlib
import os
import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import ttk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
except ImportError:
    DND_AVAILABLE = False

from PIL import Image, ImageTk

THUMB_SIZE = (220, 220)
CHUNK_SIZE = 4 * 1024 * 1024
POPCOUNT = [bin(i).count("1") for i in range(256)]


def hashes_of_file(path):
    md5 = hashlib.md5()
    sha256 = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK_SIZE), b""):
            md5.update(chunk)
            sha256.update(chunk)
    return md5.hexdigest(), sha256.hexdigest()


def exact_bit_diff(path_a, path_b, size_a, size_b):
    """Ground-truth byte-by-byte / bit-by-bit comparison - no hash collision possible."""
    common = min(size_a, size_b)
    diff_bits = 0
    first_diff_offset = None
    offset = 0
    with open(path_a, "rb") as fa, open(path_b, "rb") as fb:
        remaining = common
        while remaining > 0:
            read_len = min(CHUNK_SIZE, remaining)
            ca = fa.read(read_len)
            cb = fb.read(read_len)
            for i, (ba, bb) in enumerate(zip(ca, cb)):
                x = ba ^ bb
                if x:
                    diff_bits += POPCOUNT[x]
                    if first_diff_offset is None:
                        first_diff_offset = offset + i
            offset += read_len
            remaining -= read_len
    extra_bytes = abs(size_a - size_b)
    compared_bits = common * 8
    return diff_bits, compared_bits, first_diff_offset, extra_bytes


def format_size(num_bytes):
    for unit in ["B", "KB", "MB", "GB"]:
        if num_bytes < 1024:
            return f"{num_bytes:.0f} {unit}" if unit == "B" else f"{num_bytes:.2f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.2f} TB"


class DropSlot(ttk.Frame):
    """A single image slot: drag & drop area, file picker button, thumbnail preview."""

    def __init__(self, master, label, on_change):
        super().__init__(master, padding=10)
        self.on_change = on_change
        self.path = None
        self.photo = None

        ttk.Label(self, text=label, font=("Segoe UI", 11, "bold")).pack(anchor="w")

        self.canvas = tk.Canvas(
            self, width=THUMB_SIZE[0], height=THUMB_SIZE[1],
            bg="#f0f0f0", highlightthickness=1, highlightbackground="#c0c0c0"
        )
        self.canvas.pack(pady=6)
        self._draw_placeholder()

        self.path_label = ttk.Label(self, text="No file selected", wraplength=240, foreground="#666666")
        self.path_label.pack(fill="x")

        btn = ttk.Button(self, text="Choose file...", command=self.choose_file)
        btn.pack(pady=(6, 0), fill="x")

        if DND_AVAILABLE:
            self.canvas.drop_target_register(DND_FILES)
            self.canvas.dnd_bind("<<Drop>>", self._on_drop)

    def _draw_placeholder(self):
        self.canvas.delete("all")
        text = "Drop an image here" if DND_AVAILABLE else "Choose an image with the button"
        self.canvas.create_text(
            THUMB_SIZE[0] // 2, THUMB_SIZE[1] // 2, text=text,
            fill="#999999", width=THUMB_SIZE[0] - 20, justify="center"
        )

    def _on_drop(self, event):
        raw = event.data.strip()
        if raw.startswith("{") and raw.endswith("}"):
            raw = raw[1:-1]
        path = raw.split("} {")[0] if "} {" in raw else raw
        self.set_file(path)

    def choose_file(self):
        path = filedialog.askopenfilename(
            title="Choose a JPEG file",
            filetypes=[("JPEG images", "*.jpg *.jpeg *.jfif"), ("All files", "*.*")],
        )
        if path:
            self.set_file(path)

    def set_file(self, path):
        if not os.path.isfile(path):
            messagebox.showerror("Error", f"File not found:\n{path}")
            return
        self.path = path
        self.path_label.config(text=path)
        self._show_thumbnail(path)
        self.on_change()

    def _show_thumbnail(self, path):
        try:
            img = Image.open(path)
            img.thumbnail(THUMB_SIZE)
            self.photo = ImageTk.PhotoImage(img)
            self.canvas.delete("all")
            self.canvas.create_image(
                THUMB_SIZE[0] // 2, THUMB_SIZE[1] // 2, image=self.photo
            )
        except Exception:
            self.canvas.delete("all")
            self.canvas.create_text(
                THUMB_SIZE[0] // 2, THUMB_SIZE[1] // 2,
                text="Preview not available", fill="#cc3333", width=THUMB_SIZE[0] - 20
            )


class App:
    def __init__(self, root):
        self.root = root
        root.title("JPEG Compare - Bit-Level Identity Test")
        root.geometry("640x560")
        root.minsize(560, 520)

        style = ttk.Style()
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass

        header = ttk.Frame(root, padding=(14, 14, 14, 4))
        header.pack(fill="x")
        ttk.Label(
            header,
            text=(
                "Compares two JPEG files with 100% certainty via a direct byte-by-byte / "
                "bit-by-bit comparison (no hash collision possible). MD5 & SHA-256 are "
                "shown as well, as an additional fingerprint."
            ),
            font=("Segoe UI", 9), foreground="#444444", wraplength=600, justify="left",
        ).pack(anchor="w")

        slots_frame = ttk.Frame(root, padding=10)
        slots_frame.pack(fill="x")
        slots_frame.columnconfigure(0, weight=1)
        slots_frame.columnconfigure(1, weight=1)

        self.slot_a = DropSlot(slots_frame, "Image A", self._on_slot_change)
        self.slot_a.grid(row=0, column=0, sticky="nsew", padx=6)
        self.slot_b = DropSlot(slots_frame, "Image B", self._on_slot_change)
        self.slot_b.grid(row=0, column=1, sticky="nsew", padx=6)

        self.compare_btn = ttk.Button(root, text="Compare", command=self.compare, state="disabled")
        self.compare_btn.pack(pady=10)

        result_frame = ttk.LabelFrame(root, text="Result", padding=12)
        result_frame.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self.verdict_label = ttk.Label(
            result_frame, text="Please choose both images and compare.",
            font=("Segoe UI", 13, "bold"), wraplength=580, justify="left"
        )
        self.verdict_label.pack(anchor="w", pady=(0, 8))

        self.detail_text = tk.Text(
            result_frame, height=12, wrap="word", font=("Consolas", 9),
            state="disabled", background="#fafafa", relief="flat"
        )
        self.detail_text.pack(fill="both", expand=True)

    def _on_slot_change(self):
        ready = self.slot_a.path is not None and self.slot_b.path is not None
        self.compare_btn.config(state="normal" if ready else "disabled")

    def _set_detail(self, text):
        self.detail_text.config(state="normal")
        self.detail_text.delete("1.0", "end")
        self.detail_text.insert("1.0", text)
        self.detail_text.config(state="disabled")

    def compare(self):
        path_a, path_b = self.slot_a.path, self.slot_b.path
        try:
            size_a = os.path.getsize(path_a)
            size_b = os.path.getsize(path_b)
            md5_a, sha_a = hashes_of_file(path_a)
            md5_b, sha_b = hashes_of_file(path_b)
            diff_bits, compared_bits, first_diff_offset, extra_bytes = exact_bit_diff(
                path_a, path_b, size_a, size_b
            )
        except Exception as exc:
            messagebox.showerror("Error", f"Could not read the files:\n{exc}")
            return

        is_identical = (size_a == size_b) and (diff_bits == 0)

        lines = []
        lines.append(f"Image A: {path_a}")
        lines.append(f"  Size:     {format_size(size_a)} ({size_a} bytes / {size_a * 8} bits)")
        lines.append(f"  MD5:      {md5_a}")
        lines.append(f"  SHA-256:  {sha_a}")
        lines.append("")
        lines.append(f"Image B: {path_b}")
        lines.append(f"  Size:     {format_size(size_b)} ({size_b} bytes / {size_b * 8} bits)")
        lines.append(f"  MD5:      {md5_b}")
        lines.append(f"  SHA-256:  {sha_b}")
        lines.append("")

        if is_identical:
            self.verdict_label.config(
                text="✅ IDENTICAL - confirmed with 100% certainty via byte-by-byte comparison (0 differing bits).",
                foreground="#1a7d1a",
            )
            lines.append(f"Exact comparison: 0 of {compared_bits} bits differ.")
            lines.append("MD5 and SHA-256 fingerprints match exactly as well.")
            lines.append("=> Ground-truth result: the files are 100% bit-identical (lossless).")
            self._set_detail("\n".join(lines))
            return

        self.verdict_label.config(
            text="❌ NOT IDENTICAL - exact byte comparison shows differences.",
            foreground="#b3261e",
        )
        lines.append("Ground-truth result (byte-by-byte, independent of hashes): NOT bit-identical.")
        lines.append("")

        size_diff = abs(size_a - size_b)
        lines.append(f"File size difference: {format_size(size_diff)} ({size_diff} bytes)")
        if extra_bytes:
            lines.append(
                f"  -> {extra_bytes} trailing bytes present in one file but missing in the other "
                "(length mismatch)."
            )

        percent_bit_diff = (diff_bits / compared_bits * 100) if compared_bits else 0
        lines.append(f"Compared range: {compared_bits} bits (common length of both files)")
        lines.append(
            f"Differing bits within the compared range: {diff_bits} of {compared_bits} "
            f"({percent_bit_diff:.6f}%)"
        )
        if first_diff_offset is not None:
            lines.append(f"First differing byte at offset: {first_diff_offset} (0-indexed)")

        try:
            img_a = Image.open(path_a).convert("RGB")
            img_b = Image.open(path_b).convert("RGB")
        except Exception as exc:
            lines.append(f"\nPixel comparison not possible: {exc}")
            self._set_detail("\n".join(lines))
            return

        if img_a.size != img_b.size:
            lines.append(
                f"\nImage dimensions differ: {img_a.size[0]}x{img_a.size[1]} "
                f"vs. {img_b.size[0]}x{img_b.size[1]} -> a direct pixel comparison is not possible."
            )
            self._set_detail("\n".join(lines))
            return

        pixels_a = img_a.tobytes()
        pixels_b = img_b.tobytes()
        total = len(pixels_a)
        diff_sum = 0
        max_diff = 0
        diff_count = 0
        for pa, pb in zip(pixels_a, pixels_b):
            d = pa - pb if pa > pb else pb - pa
            if d:
                diff_count += 1
                diff_sum += d
                if d > max_diff:
                    max_diff = d

        percent_diff_bytes = (diff_count / total * 100) if total else 0
        avg_diff = (diff_sum / diff_count) if diff_count else 0
        width, height = img_a.size
        total_pixels = width * height

        lines.append("")
        lines.append(f"Image dimensions: {width}x{height} pixels ({total_pixels} pixels)")
        lines.append(f"Differing colour-channel values: {diff_count} of {total} ({percent_diff_bytes:.4f}%)")
        lines.append(f"Average deviation (where different): {avg_diff:.2f} of 255")
        lines.append(f"Maximum deviation of a single value: {max_diff} of 255")
        if diff_count == 0:
            lines.append(
                "\nNote: the decoded pixel values are identical, but the raw file bits differ"
                "\n(e.g. different metadata/compression settings in the file container)."
            )

        self._set_detail("\n".join(lines))


def main():
    if DND_AVAILABLE:
        root = TkinterDnD.Tk()
    else:
        root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
