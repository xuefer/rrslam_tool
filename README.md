# RRSLAM Map Tool (`rrslam_tool.py`)

A lightweight command-line utility for unpacking, editing, and repacking **Roborock** vacuum cleaner `RRSLAM` (v2) binary map files. 

It allows you to export the robot's internal occupancy grid map into a standard grayscale PNG image—automatically correcting the vertical orientation to match the mobile app—so you can manually clean up map artifacts (such as mirror/glass reflections, phantom rooms, or noisy walls) in any image editor and pack it back with a valid MD5 checksum.

---

## Features

- **Lossless Round-Trip Conversion**: Converts binary `RRSLAM` v2 maps to 8-bit grayscale PNGs and back without altering map metadata (`left`, `top`, scale, or header flags).
- **Automatic Orientation Alignment**: Flips the grid vertically during export/import so you edit the map in the exact same orientation displayed in the mobile app.
- **Grayscale Tolerance Normalization**: Automatically snaps near-`128` (`125–131`) pixel values back to exact `0x80` (`128`) upon import to prevent color-space shifts introduced by image editors.
- **Integrity Verification & Checksum Regeneration**: Validates file structure and MD5 signatures before processing, and computes a fresh MD5 footer when repacking.

---

## Requirements

### Local Machine
- Python 3.7+
- `numpy`
- `Pillow`

Install dependencies via `pip`:

```bash
pip install numpy pillow
```

### Vacuum Robot
- **Rooted device with SSH access enabled** (e.g., via Valetudo / dustbuilder).

---

## Usage

### 1. Retrieve the map file from the robot

Use `scp` to download `/mnt/data/rockrobo/user_map0` from your rooted vacuum to your local machine, and keep a safe backup copy before making any changes:

```bash
scp root@<ROBOT_IP>:/mnt/data/rockrobo/user_map0 ./user_map0
cp ./user_map0 ./user_map0.bak
```

> **Note:** On robots running an older Dropbear SSH server (without SFTP support), modern OpenSSH `scp` clients may require the legacy `-O` flag (e.g., `scp -O root@<ROBOT_IP>:...`).

### 2. Export the binary map to PNG

Extract the occupancy grid from `user_map0` into an editable PNG:

```bash
python rrslam_tool.py export user_map0 map_edit.png
```

### 3. Edit the PNG

Open `map_edit.png` in an image editor (such as GIMP, Photoshop, MS Paint, or Aseprite) to clean up unwanted artifacts.

> **Important Editing Guidelines:**
> - **Do not resize or crop** the image canvas. The dimensions must match the original map exactly.
> - **Disable anti-aliasing / feathering**: Always use a hard-edged **Pencil** tool rather than a soft Brush or Eraser. Anti-aliased edges create intermediate grayscale values that the robot may interpret as low-confidence obstacles.
> - **Standard Pixel Values**:
>   - `0` (`0x00`, Black): Walls / Obstacles
>   - `128` (`0x80`, Gray): Unexplored / Unknown area
>   - `255` (`0xFF`, White): Explored / Traversable floor

### 4. Import the edited PNG back to a binary map

Pack your edited PNG back into the `RRSLAM` binary format using the original map as a metadata template:

```bash
python rrslam_tool.py import user_map0 map_edit.png user_map0_edited
```

### 5. Upload and apply the modified map on the robot

1. **Ensure the robot is docked** (charging on its base) before overwriting the map file.
2. Upload the edited map (adding `-O` if required by Dropbear) and overwrite `/mnt/data/rockrobo/user_map0`:

```bash
scp ./user_map0_edited root@<ROBOT_IP>:/mnt/data/rockrobo/user_map0_edited
ssh root@<ROBOT_IP> "cp /mnt/data/rockrobo/user_map0_edited /mnt/data/rockrobo/user_map0"
```

3. **Reload the map without rebooting**: Start a cleaning cycle (via the mobile app, Valetudo, or physical button) and **immediately stop/pause it**. This forces the robot to reload `user_map0` from disk. *(If the updated map does not appear, run `ssh root@<ROBOT_IP> "reboot"` as a fallback.)*

---

## `RRSLAM` v2 Binary Format Specification

The tool expects and produces little-endian binary files structured as follows:

| Section | Size | Description |
| :--- | :--- | :--- |
| **Header** | `30 bytes` | • `magic` (`6B`): ASCII `RRSLAM`<br>• `version` (`2B`, `uint16`): Format version (`2`)<br>• `scale_x` (`2B`, `uint16`) & `scale_y` (`4B`, `uint32`): Scale/resolution metadata<br>• `left` (`4B`, `int32`) & `top` (`4B`, `int32`): World coordinate origin offset<br>• `width` (`4B`, `uint32`) & `height` (`4B`, `uint32`): Map dimensions in pixels |
| **Payload** | `width * height` bytes | Row-major `uint8` occupancy grid stored bottom-to-top. |
| **Footer** | `16 bytes` | Raw 128-bit MD5 digest computed exclusively over the **Payload** bytes. |

---

## Disclaimer

- **Device Compatibility**: This tool has been tested on the **Roborock G10S** only. Other models using `RRSLAM` v2 may work, but behavior is not guaranteed.
- **Use at Your Own Risk**: Modifying internal firmware/map files is done at your own risk. Always keep a backup (`user_map0.bak`) of your original map files before pushing modified maps back to your device.