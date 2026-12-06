#!/usr/bin/python3
import hashlib
import os
import struct
import sys

import numpy as np
from PIL import Image

HEADER_FMT = "<6sHHIiiII"  # magic(6), ver(2), scale_x(2), scale_y(4), left(4), top(4), width(4), height(4)
HEADER_LEN = struct.calcsize(HEADER_FMT)  # 30 bytes
MD5_LEN = 16


def parse_rrslam(filepath):
    try:
        with open(filepath, "rb") as f:
            raw = bytearray(f.read())
    except FileNotFoundError:
        raise ValueError(f"Map file not found: '{filepath}'. Please check the file path.")
    except PermissionError:
        raise ValueError(f"Permission denied when reading '{filepath}'. Check file permissions.")
    except OSError as e:
        raise ValueError(f"Failed to read map file '{filepath}': {e}")

    if len(raw) < HEADER_LEN + MD5_LEN:
        raise ValueError(
            f"File is too small ({len(raw)} bytes) to be a valid RRSLAM map "
            f"(minimum expected: {HEADER_LEN + MD5_LEN} bytes)."
        )

    magic, ver, scale_x, scale_y, left, top, width, height = struct.unpack(
        HEADER_FMT, raw[:HEADER_LEN]
    )
    if magic != b"RRSLAM" or ver != 2:
        raise ValueError(
            f"Unsupported RRSLAM format: magic={magic!r}, version={ver}. "
            f"Expected magic=b'RRSLAM' and version=2."
        )

    pixel_len = width * height
    expected_size = HEADER_LEN + pixel_len + MD5_LEN
    if len(raw) != expected_size:
        raise ValueError(
            f"Unexpected file size: got {len(raw)} bytes, expected {expected_size} bytes "
            f"({HEADER_LEN} header + {width}x{height} pixels + {MD5_LEN} MD5 footer)."
        )

    pixels = raw[HEADER_LEN : HEADER_LEN + pixel_len]
    footer_md5 = bytes(raw[-MD5_LEN:])
    actual_md5 = hashlib.md5(pixels).digest()
    if actual_md5 != footer_md5:
        raise ValueError(
            f"MD5 checksum mismatch: the map file may be corrupted or modified outside this tool. "
            f"Expected {footer_md5.hex()}, got {actual_md5.hex()}."
        )

    meta = {
        "left": left,
        "top": top,
        "width": width,
        "height": height,
        "pixel_len": pixel_len,
    }
    return raw, meta


def export_png(map_path, out_png):
    raw, meta = parse_rrslam(map_path)
    w, h = meta["width"], meta["height"]
    grid = np.frombuffer(raw[HEADER_LEN : HEADER_LEN + meta["pixel_len"]], dtype=np.uint8).reshape((h, w))

    # Flip vertically so the exported image matches the mobile app orientation
    grid_flipped = np.flipud(grid)

    try:
        Image.fromarray(grid_flipped, mode="L").save(out_png)
    except OSError as e:
        raise ValueError(f"Failed to save PNG image to '{out_png}': {e}")

    print(
        f"[OK] Exported PNG (vertically flipped): {out_png} | "
        f"Resolution: {w}x{h} | Offset: ({meta['left']}, {meta['top']})"
    )


def import_png(orig_map_path, edited_png, out_map_path):
    raw, meta = parse_rrslam(orig_map_path)
    w, h = meta["width"], meta["height"]

    try:
        edited_img = Image.open(edited_png).convert("L")
    except FileNotFoundError:
        raise ValueError(f"Edited PNG file not found: '{edited_png}'.")
    except OSError as e:
        raise ValueError(f"Unable to open or decode image '{edited_png}': {e}")

    if edited_img.size != (w, h):
        raise ValueError(
            f"Image dimension mismatch: expected {w}x{h} to match the original map, "
            f"but got {edited_img.size[0]}x{edited_img.size[1]}. "
            f"Do not crop or resize the canvas while editing."
        )

    grid_edited = np.array(edited_img, dtype=np.uint8)
    # Normalize near-128 grayscale values produced by image editors back to exact 0x80 (128)
    grid_edited[(grid_edited >= 125) & (grid_edited <= 131)] = 0x80

    # Flip vertically again to restore the robot's底层 SLAM coordinate layout
    grid_restored = np.flipud(grid_edited)

    new_pixels = grid_restored.tobytes()
    raw[HEADER_LEN : HEADER_LEN + meta["pixel_len"]] = new_pixels
    raw[-MD5_LEN:] = hashlib.md5(new_pixels).digest()

    try:
        with open(out_map_path, "wb") as f:
            f.write(raw)
    except OSError as e:
        raise ValueError(f"Failed to write output map to '{out_map_path}': {e}")

    print(
        f"[OK] Repacked map (orientation restored): {out_map_path} | "
        f"Resolution: {w}x{h} | New MD5: {raw[-MD5_LEN:].hex()}"
    )


def main(*args):
    if len(args) < 1:
        print("Usage:")
        print("  1. Export PNG: python rrslam_tool.py export <input_map> <output_png>")
        print("  2. Import PNG: python rrslam_tool.py import <original_map> <edited_png> <output_map>")
        return 1

    cmd = args[0].lower()
    try:
        if cmd == "export":
            if len(args) < 3:
                print("Error: 'export' requires <input_map> and <output_png>.")
                print("Example: python rrslam_tool.py export user_map0 map_edit.png")
                return 1
            export_png(args[1], args[2])
        elif cmd == "import":
            if len(args) < 4:
                print("Error: 'import' requires <original_map>, <edited_png>, and <output_map>.")
                print("Example: python rrslam_tool.py import user_map0 map_edit.png user_map0_edited")
                return 1
            import_png(args[1], args[2], args[3])
        else:
            print(f"Error: Unknown command '{args[0]}'. Available commands: export, import.")
            return 1
    except ValueError as e:
        print(f"Error: {e}")
        return 1

    return 0


if __name__ == "__main__":
    os._exit(main(*sys.argv[1:]))
