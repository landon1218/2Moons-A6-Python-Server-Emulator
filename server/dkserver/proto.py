"""Wire format for the 2007 Acclaim 2Moons client (see PROTOCOL.md).

Packet: 16-byte big-endian header + payload, XOR-"encrypted" from byte 4 and CRC32-checked.
  0  u32 crc32(enc[4:size])   4 u16 seq   6 u16 size   8 u32 field8   12 u32 msg id   16.. payload
"""
import struct, zlib

# Standard reflected CRC32 table (identical to the client's table at 0x99ec40); the cipher uses its low bytes.
_TABLE = []
for n in range(256):
    c = n
    for _ in range(8):
        c = (c >> 1) ^ 0xEDB88320 if c & 1 else c >> 1
    _TABLE.append(c)
_PAD = bytes(_TABLE[i & 0xFF] & 0xFF for i in range(0x400))

HDR = 16
MAX_PACKET = 0x400
DEFAULT_KEY = 0x0F          # key0 ^ key1 before the handshake reply changes it


_MASKS = {}                 # (key, length) -> the whole pad as one number: one XOR instead of one for each byte


def xor(buf: bytes, k: int) -> bytes:
    n = len(buf); m = _MASKS.get((k, n))
    if m is None: m = _MASKS[k, n] = int.from_bytes(bytes(4) + bytes(p ^ k for p in _PAD[4:n]), "little")
    return (int.from_bytes(buf, "little") ^ m).to_bytes(n, "little")


def encode(msg_id: int, payload: bytes, seq: int = 0, field8: int = 0, key: int = DEFAULT_KEY) -> bytes:
    size = HDR + len(payload)
    if size > MAX_PACKET:
        raise ValueError("packet too large: %d" % size)
    plain = struct.pack(">IHHII", 0, seq, size, field8, msg_id) + payload
    enc = xor(plain, key)
    return struct.pack(">I", zlib.crc32(enc[4:])) + enc[4:]


class Decoder:
    """Stream reassembly + decryption. feed() returns list of (msg_id, seq, field8, payload, raw_plain)."""

    def __init__(self):
        self.buf = bytearray()
        self.key = DEFAULT_KEY

    def feed(self, data: bytes):
        self.buf += data
        out = []
        while len(self.buf) >= HDR:
            # size field is encrypted: decrypt bytes 6..7 to read it
            size = ((self.buf[6] ^ _PAD[6] ^ self.key) << 8) | (self.buf[7] ^ _PAD[7] ^ self.key)
            if size < HDR or size > MAX_PACKET:
                raise ValueError("bad packet size %d (key %02x) buf=%s" % (size, self.key, bytes(self.buf[:32]).hex()))
            if len(self.buf) < size:
                break
            raw = bytes(self.buf[:size]); del self.buf[:size]
            crc = struct.unpack(">I", raw[:4])[0]
            if zlib.crc32(raw[4:]) != crc:
                raise ValueError("crc mismatch")
            plain = xor(raw, self.key)
            _, seq, _, field8, msg_id = struct.unpack(">IHHII", plain[:HDR])
            out.append((msg_id, seq, field8, plain[HDR:], plain))
        return out


def cstr(b: bytes, enc="cp1252") -> str:
    i = b.find(b"\0")
    return (b if i < 0 else b[:i]).decode(enc, "replace")


def fixstr(s: str, n: int, enc="cp1252") -> bytes:
    b = s.encode(enc, "replace")[: n - 1]
    return b + b"\0" * (n - len(b))
