"""Session/connection layer: handshake (0x20080/81/82), reliable sequencing + ACK (0x20005), ping."""
import asyncio, struct, time, logging, os
from .proto import Decoder, encode, DEFAULT_KEY

log = logging.getLogger("net")
START = time.monotonic()
LOG_PACKETS = False                                # config "packet_log": every packet to logs/packets.log (for working on the server; it costs time)
PKTLOG = None                                      # the open file; a tool that puts one here wants the log too
QUIET = (0x20083, 0x20084, 0x50f0033)              # not in the packet log: pings, voice (25 a second)


def now_ms():
    return int((time.monotonic() - START) * 1000) & 0xFFFFFFFF


def pktlog(line):
    global PKTLOG
    if PKTLOG is None:
        os.makedirs(os.path.join(os.path.dirname(__file__), "..", "logs"), exist_ok=True)
        PKTLOG = open(os.path.join(os.path.dirname(__file__), "..", "logs", "packets.log"), "a", buffering=1)
    PKTLOG.write(time.strftime("%H:%M:%S ") + line + "\n")


def hexs(b, n=96):
    h = b[:n].hex(" ")
    return h + (" ..(+%d)" % (len(b) - n) if len(b) > n else "")


class Session:
    """One TCP client. Subclasses register handlers in HANDLERS {msg_id: method_name}."""
    HANDLERS = {}
    NAMES = {}
    server_name = "server"

    def __init__(self, reader, writer, server):
        self.r, self.w, self.server = reader, writer, server
        self.dec = Decoder()
        self.key = DEFAULT_KEY
        self.out_seq = 0
        self.handshaken = False
        self.peer = writer.get_extra_info("peername")
        self.closed = False
        self.clock_ref = None
        self.waiting = []

    def client_now(self, ahead_ms=0):
        """The client's game clock in ms (MoveInfo timestamps must use it: the client schedules each MoveInfo
        on a per-actor timeline at that time).  The 0x20081 handshake reply syncs the client clock to our
        now_ms() (verified: client DAT_00b5c6ec->vt+0x20 == now_ms within a few ms)."""
        return (now_ms() + ahead_ms) & 0xFFFFFFFF

    waiting = ()                          # packets on their way out (flush_out)
    server = None

    # ---------- sending ----------
    def send(self, msg_id, payload=b"", field8=0, quiet=False):
        reliable = not (msg_id & 0x80)
        if reliable:
            self.out_seq = (self.out_seq + 1) & 0xFFFF
        seq = self.out_seq if reliable else 0
        pkt = encode(msg_id, payload, seq=seq, field8=field8, key=self.key)
        if (LOG_PACKETS or PKTLOG) and not quiet: pktlog("%s S>C %08x %-22s seq=%d len=%d f8=%x | %s" % (self.server_name, msg_id, self.NAMES.get(msg_id, ""), seq, len(pkt), field8, hexs(payload)))
        if self.closed: return
        try: loop = asyncio.get_running_loop()
        except RuntimeError: return self.w.write(pkt)           # a test without a loop
        if not self.waiting: loop.call_soon(self.flush_out)
        self.waiting.append(pkt)

    def flush_out(self):
        """Everything sent since the last look at the network leaves in one piece: a system call for each packet cost more than the packet."""
        out, self.waiting = self.waiting, []
        if out and not self.closed: self.w.write(b"".join(out))

    def hang_up(self):
        """Ends the connection; what was said before still arrives."""
        self.flush_out()
        self.w.close()

    # ---------- receiving ----------
    async def run(self):
        log.info("%s: connection from %s", self.server_name, self.peer)
        try:
            while True:
                data = await self.r.read(65536)
                if not data:
                    break
                for msg_id, seq, f8, payload, _ in self.dec.feed(data):
                    if (LOG_PACKETS or PKTLOG) and msg_id not in QUIET: pktlog("%s C>S %08x %-22s seq=%d f8=%x | %s" % (self.server_name, msg_id, self.NAMES.get(msg_id, ""), seq, f8, hexs(payload)))
                    if not (msg_id & 0x80) and msg_id >> 16 != 2:
                        self.send(0x20005, struct.pack(">HH", seq, 0))   # ACK reliable client message
                    await self.dispatch(msg_id, seq, f8, payload)
                self.flush_out()
                await self.w.drain()
        except (ConnectionError, asyncio.IncompleteReadError) as e:
            log.info("%s: %s disconnected (%s)", self.server_name, self.peer, e)
        except Exception:
            log.exception("%s: session error", self.server_name)
        finally:
            try: self.flush_out()
            except Exception: pass
            self.closed = True
            await self.on_close()
            try:
                self.w.close()
            except Exception:
                pass
            log.info("%s: closed %s", self.server_name, self.peer)

    async def dispatch(self, msg_id, seq, f8, payload):
        if msg_id == 0x20080:
            client_time = struct.unpack(">I", payload[:4])[0]
            k0, k1 = 0x00, DEFAULT_KEY            # keep k0^k1 == 0x0F (same key both ways)
            body = struct.pack(">II", now_ms(), client_time) + bytes([k0, 0, 0, 0, k1, 0, 0, 0]) + b"\0" * 64
            self.send(0x20081, body)
            self.key = k0 ^ k1
            self.dec.key = self.key
            return
        if msg_id == 0x20082:
            self.handshaken = True
            await self.on_handshake()
            return
        if msg_id == 0x20005:
            return                                 # client ACK of our reliable message
        if msg_id == 0x20083:
            # client ping: +0x10 u32 client time (BE) -> 0x20084 echo; client checks echo <= its clock
            # and uses it for RTT/time sync (FUN_00443960). Unanswered, the client re-pings every ~64 ms.
            self.send(0x20084, payload[:4], quiet=True)
            self.clock_ref = (struct.unpack(">I", payload[:4])[0], time.monotonic())
            return
        if msg_id == 0x20084:
            return
        h = self.HANDLERS.get(msg_id)
        if h:
            try:
                await getattr(self, h)(payload, f8)
            except Exception:
                # one bad message must not drop the player's connection
                log.exception("%s: handler %s failed for msg %08x", self.server_name, h, msg_id)
        else:
            log.warning("%s: unhandled msg %08x len=%d %s", self.server_name, msg_id, len(payload), payload[:64].hex())

    async def on_handshake(self):
        pass

    async def on_close(self):
        pass


async def serve(session_cls, host, port, server):
    async def cb(r, w):
        await session_cls(r, w, server).run()
    srv = await asyncio.start_server(cb, host, port)
    log.info("%s listening on %s:%d", session_cls.server_name, host, port)
    return srv
