"""Remove metadata (EXIF / XMP / IPTC / text chunks) from storyboard images without re-encoding them.

No imaging library is needed: the container formats are walked byte by byte and only metadata blocks are
dropped; the compressed pixel data is copied unchanged. A file that cannot be parsed is refused (ValueError).
Security review A3 (location, device and names in EXIF must not leak into the SRS export).
Side effect (documented): the EXIF orientation flag goes away with the EXIF block, so a phone photo taken in
portrait may show rotated; the user rotates it before upload.
"""
import struct

JPEG_DROP = {0xE1, 0xED, 0xFE}  # APP1 (Exif, XMP), APP13 (Photoshop / IPTC), COM (comments)
PNG_DROP = {b"eXIf", b"tEXt", b"zTXt", b"iTXt", b"tIME"}
WEBP_DROP = {b"EXIF", b"XMP "}


def strip_jpeg(data: bytes) -> bytes:
    if data[:2] != b"\xff\xd8":
        raise ValueError("not a jpeg")
    out = bytearray(b"\xff\xd8")
    i = 2
    n = len(data)
    while i < n:
        if data[i] != 0xFF:
            raise ValueError("bad marker")
        while i < n and data[i] == 0xFF:  # fill bytes
            i += 1
        if i >= n:
            raise ValueError("truncated")
        marker = data[i]
        i += 1
        if marker == 0xD9:  # EOI
            out += b"\xff\xd9"
            return bytes(out)
        if 0xD0 <= marker <= 0xD7 or marker == 0x01:
            out += bytes((0xFF, marker))
            continue
        if i + 2 > n:
            raise ValueError("truncated")
        length = struct.unpack(">H", data[i:i + 2])[0]
        if length < 2 or i + length > n:
            raise ValueError("bad segment length")
        segment = data[i:i + length]
        i += length
        if marker == 0xDA:  # start of scan: the rest is entropy-coded data, copied verbatim
            out += bytes((0xFF, marker)) + segment + data[i:]
            return bytes(out)
        if marker not in JPEG_DROP:
            out += bytes((0xFF, marker)) + segment
    raise ValueError("no image data")


def strip_png(data: bytes) -> bytes:
    sig = b"\x89PNG\r\n\x1a\n"
    if not data.startswith(sig):
        raise ValueError("not a png")
    out = bytearray(sig)
    i = len(sig)
    n = len(data)
    while i + 12 <= n:
        length = struct.unpack(">I", data[i:i + 4])[0]
        ctype = data[i + 4:i + 8]
        end = i + 12 + length
        if end > n:
            raise ValueError("truncated chunk")
        if ctype not in PNG_DROP:
            out += data[i:end]
        i = end
        if ctype == b"IEND":
            return bytes(out)
    raise ValueError("no IEND")


def strip_webp(data: bytes) -> bytes:
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise ValueError("not a webp")
    total = struct.unpack("<I", data[4:8])[0] + 8
    if total > len(data):
        raise ValueError("truncated")
    body = bytearray()
    i = 12
    while i + 8 <= total:
        fourcc = data[i:i + 4]
        size = struct.unpack("<I", data[i + 4:i + 8])[0]
        end = i + 8 + size + (size & 1)
        if i + 8 + size > total:
            raise ValueError("truncated chunk")
        chunk = bytearray(data[i:min(end, total)])
        if fourcc == b"VP8X" and size >= 1:
            chunk[8] &= ~(0x08 | 0x04) & 0xFF  # clear the EXIF and XMP flags
        if fourcc not in WEBP_DROP:
            body += chunk
        i = end
    if not body:
        raise ValueError("empty webp")
    return b"RIFF" + struct.pack("<I", len(body) + 4) + b"WEBP" + bytes(body)


STRIPPERS = {"jpg": strip_jpeg, "jpeg": strip_jpeg, "png": strip_png, "webp": strip_webp}


def strip_metadata(ext: str, data: bytes) -> bytes:
    return STRIPPERS[ext](data)
