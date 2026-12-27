"""Mock internal service: supplier images. The only target SSRF can reach.

Everything here is fake. Images are drawn in code, so no files are needed.
"""

import struct
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SIZE = 320
LAMPS = {"/copper.png": (201, 111, 74), "/moss.png": (96, 128, 88), "/night.png": (52, 78, 120)}


def draw_lamp(colour):
    """A pendant lamp with a light cone, as PNG bytes."""
    rows = bytearray()
    for y in range(SIZE):
        rows.append(0)  # PNG filter type: none
        for x in range(SIZE):
            offset = abs(x - SIZE // 2)
            pixel = (30, 50, 56)
            if y < 90 and offset < 2:
                pixel = (200, 205, 200)
            elif 90 <= y < 170 and offset < 18 + (y - 90):
                pixel = colour
            elif y >= 170 and offset < 98 + (y - 170) // 3:
                glow = max(0.0, 1 - (y - 170) / 150) * 0.8
                pixel = tuple(int(b + (g - b) * glow) for b, g in zip(pixel, (255, 210, 120)))
            rows.extend(pixel)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b""))


IMAGES = {path: draw_lamp(colour) for path, colour in LAMPS.items()}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        host = self.headers.get("Host", "").split(":")[0]
        image = IMAGES.get(self.path) if host == "images.supplier.test" else None
        if image:
            self.reply(200, "image/png", image)
        else:
            self.reply(404, "text/plain", b"not found\n")

    def reply(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 80), Handler).serve_forever()
