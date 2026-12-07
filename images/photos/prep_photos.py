"""Strip image metadata, fix orientation, and resize for static hosting."""

from pathlib import Path
import sys
from PIL import Image, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_RAW_DIR = SCRIPT_DIR / "raw"
DEFAULT_OUT_DIR = SCRIPT_DIR
MAX_EDGE = 1800
JPEG_QUALITY = 85
EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def is_under(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def clean_image(src: Path, dst: Path) -> None:
    with Image.open(src) as img:
        img = ImageOps.exif_transpose(img)
        img.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)

        mode = "RGBA" if img.mode in ("RGBA", "LA") or (
            img.mode == "P" and "transparency" in img.info
        ) else "RGB"
        if img.mode != mode:
            img = img.convert(mode)

        clean = Image.new(mode, img.size)
        clean.putdata(list(img.getdata()))

        dst.parent.mkdir(parents=True, exist_ok=True)
        suffix = dst.suffix.lower()

        if suffix in (".jpg", ".jpeg"):
            if clean.mode == "RGBA":
                clean = clean.convert("RGB")
            clean.save(dst, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        elif suffix == ".webp":
            clean.save(dst, format="WEBP", quality=JPEG_QUALITY, method=6)
        elif suffix == ".png":
            clean.save(dst, format="PNG", optimize=True)


def main() -> None:
    force = "--force" in sys.argv[1:]
    args = [a for a in sys.argv[1:] if a != "--force"]

    raw_dir = Path(args[0]) if len(args) >= 1 else DEFAULT_RAW_DIR
    out_dir = Path(args[1]) if len(args) >= 2 else DEFAULT_OUT_DIR

    if not raw_dir.exists():
        raw_dir.mkdir(parents=True, exist_ok=True)
        print(f"created {raw_dir} — drop raw photos there and re-run")
        return

    out_inside_raw = is_under(out_dir, raw_dir) and out_dir.resolve() != raw_dir.resolve()

    files = sorted(
        p for p in raw_dir.rglob("*")
        if p.is_file()
        and p.suffix.lower() in EXTS
        and not (out_inside_raw and is_under(p, out_dir))
    )
    if not files:
        print(f"no new images found in {raw_dir}")
        return

    processed = 0
    skipped = 0

    for src in files:
        rel = Path(*[part.lower() for part in src.relative_to(raw_dir).parts])
        dst = out_dir / rel

        if dst.resolve() == src.resolve():
            continue

        if not force and dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
            skipped += 1
            continue

        clean_image(src, dst)
        kb = dst.stat().st_size // 1024
        print(f"{src} -> {dst} ({kb} KB)")
        processed += 1

    print(f"done: {processed} processed, {skipped} skipped")


if __name__ == "__main__":
    main()