"""Grayscale and RGB buffers with a stdlib PNG codec.

Pillow and numpy stay the preferred libraries. Their native modules are blocked
by application control on some machines, so read and write stay on this codec
and normalized cross-correlation can run without them. TODO(OQ-06).
"""

import struct
import zlib
from pathlib import Path

_SIG = b"\x89PNG\r\n\x1a\n"
_Color = int | tuple[int, int, int]


class Raster:
    """Small image used by recognition, replay, and the clip recorder."""

    def __init__(self, mode: str, size: tuple[int, int], color: _Color = 0) -> None:
        if mode not in {"L", "RGB"}:
            raise ValueError("mode must be L or RGB")
        self.mode = mode
        self.width, self.height = size
        if self.width < 0 or self.height < 0:
            raise ValueError("negative size")
        self._channels = 1 if mode == "L" else 3
        pattern = _fill(mode, color)
        count = self.width * self.height
        self.data = bytearray(pattern * count)

    def __enter__(self) -> "Raster":
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    @property
    def size(self) -> tuple[int, int]:
        return (self.width, self.height)

    @property
    def shape(self) -> tuple[int, int]:
        """Height then width, matching the array layout readers already use."""
        return (self.height, self.width)

    def getpixel(self, xy: tuple[int, int]) -> int | tuple[int, int, int]:
        x, y = xy
        start = (y * self.width + x) * self._channels
        sample = self.data[start : start + self._channels]
        if self.mode == "L":
            return int(sample[0])
        return (int(sample[0]), int(sample[1]), int(sample[2]))

    def crop(self, box: tuple[int, int, int, int]) -> "Raster":
        left, upper, right, lower = box
        left = min(max(left, 0), self.width)
        upper = min(max(upper, 0), self.height)
        right = min(max(right, 0), self.width)
        lower = min(max(lower, 0), self.height)
        width = max(0, right - left)
        height = max(0, lower - upper)
        out = Raster(self.mode, (width, height))
        channels = self._channels
        for row in range(height):
            src = ((upper + row) * self.width + left) * channels
            dst = row * width * channels
            out.data[dst : dst + width * channels] = self.data[src : src + width * channels]
        return out

    def resize(self, size: tuple[int, int]) -> "Raster":
        width, height = size
        if width < 1 or height < 1 or self.width < 1 or self.height < 1:
            return Raster(self.mode, (max(width, 1), max(height, 1)))
        out = Raster(self.mode, (width, height))
        channels = self._channels
        for y in range(height):
            sy = min(self.height - 1, (y * self.height) // height)
            for x in range(width):
                sx = min(self.width - 1, (x * self.width) // width)
                src = (sy * self.width + sx) * channels
                dst = (y * width + x) * channels
                out.data[dst : dst + channels] = self.data[src : src + channels]
        return out

    def paste(self, other: "Raster", xy: tuple[int, int]) -> None:
        source = other if other.mode == self.mode else other.convert(self.mode)
        x, y = xy
        channels = self._channels
        for row in range(source.height):
            dy = y + row
            if dy < 0 or dy >= self.height:
                continue
            sx0 = 0
            dx0 = x
            if dx0 < 0:
                sx0 = -dx0
                dx0 = 0
            length = min(source.width - sx0, self.width - dx0)
            if length <= 0:
                continue
            src = (row * source.width + sx0) * channels
            dst = (dy * self.width + dx0) * channels
            span = length * channels
            self.data[dst : dst + span] = source.data[src : src + span]

    def convert(self, mode: str) -> "Raster":
        if mode == self.mode:
            copy = Raster(self.mode, (self.width, self.height))
            copy.data[:] = self.data
            return copy
        if mode == "L":
            out = Raster("L", (self.width, self.height))
            for index in range(self.width * self.height):
                start = index * self._channels
                sample = self.data[start : start + self._channels]
                out.data[index] = sum(sample) // len(sample)
            return out
        out = Raster("RGB", (self.width, self.height))
        for index, value in enumerate(self.data):
            start = index * 3
            out.data[start : start + 3] = bytes((value, value, value))
        return out

    def fill_noise(self, seed: int) -> None:
        import random

        rng = random.Random(seed)
        for index in range(len(self.data)):
            self.data[index] = rng.randrange(256)

    def save(self, path: str | Path) -> None:
        Path(path).write_bytes(encode_png(self))

    @classmethod
    def open(cls, path: str | Path) -> "Raster":
        return load_image(path)


def load_image(path: str | Path) -> Raster:
    """Read a PNG with the stdlib codec. Other formats need Pillow."""
    file = Path(path)
    blob = file.read_bytes()
    if blob.startswith(_SIG):
        return decode_png(blob)
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError("unreadable image") from exc
    with Image.open(file) as image:
        rgb = image.convert("RGB")
        raster = Raster("RGB", rgb.size)
        raster.data[:] = rgb.tobytes()
        return raster


def encode_png(image: Raster) -> bytes:
    color_type = 0 if image._channels == 1 else 2
    raw = bytearray()
    stride = image.width * image._channels
    for y in range(image.height):
        raw.append(0)
        start = y * stride
        raw.extend(image.data[start : start + stride])
    ihdr = struct.pack(">IIBBBBB", image.width, image.height, 8, color_type, 0, 0, 0)
    body = _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    return _SIG + body + _chunk(b"IEND", b"")


def decode_png(blob: bytes) -> Raster:
    if len(blob) < 8 or blob[:8] != _SIG:
        raise ValueError("not a png")
    pos = 8
    width = height = 0
    color_type = 0
    idat = bytearray()
    while pos + 8 <= len(blob):
        length = struct.unpack(">I", blob[pos : pos + 4])[0]
        tag = blob[pos + 4 : pos + 8]
        end = pos + 8 + length
        if end + 4 > len(blob):
            raise ValueError("truncated png")
        chunk = blob[pos + 8 : end]
        crc = struct.unpack(">I", blob[end : end + 4])[0]
        if (zlib.crc32(tag + chunk) & 0xFFFFFFFF) != crc:
            raise ValueError("bad png crc")
        if tag == b"IHDR":
            header = struct.unpack(">IIBBBBB", chunk)
            width, height, bit_depth, color_type, _comp, _filt, interlace = header
            if bit_depth != 8 or interlace != 0:
                raise ValueError("unsupported png")
        elif tag == b"IDAT":
            idat.extend(chunk)
        elif tag == b"IEND":
            break
        pos = end + 4
    channels = {0: 1, 2: 3, 4: 2, 6: 4}.get(color_type)
    if channels is None or width < 1 or height < 1:
        raise ValueError("unsupported png")
    raw = zlib.decompress(bytes(idat))
    stride = width * channels
    pixels = bytearray()
    offset = 0
    for _ in range(height):
        if offset >= len(raw) or raw[offset] != 0:
            raise ValueError("unsupported png filter")
        offset += 1
        pixels.extend(raw[offset : offset + stride])
        offset += stride
    mode = "L" if channels == 1 else "RGB"
    image = Raster(mode, (width, height))
    if channels in {1, 3}:
        image.data[:] = pixels
        return image
    keep = 1 if channels == 2 else 3
    image = Raster("L" if keep == 1 else "RGB", (width, height))
    for index in range(width * height):
        start = index * channels
        image.data[index * keep : (index + 1) * keep] = pixels[start : start + keep]
    return image


def _fill(mode: str, color: _Color) -> bytes:
    if mode == "L":
        value = color if isinstance(color, int) else color[0]
        return bytes((value & 255,))
    if isinstance(color, int):
        return bytes((color & 255, color & 255, color & 255))
    return bytes(channel & 255 for channel in color)


def _chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)
