"""Gateway Modbus TCP ke RTU untuk Linux. Hanya memakai pustaka standar."""
from pathlib import Path
from contextlib import ExitStack
import json, fcntl, os, select, socketserver, struct, threading, tty, time, datetime
import termios as t

DEVICE = "/dev/ttyACM0"
BAUD = 9600
TIMEOUT = 2.0
HOST = "0.0.0.0"
CONFIG = Path(__file__).with_name("devices.json")

lock = threading.Lock()
fd = None

def crc(data):
    value = 0xffff
    for byte in data:
        value ^= byte
        for _ in range(8):
            value = (value >> 1) ^ (0xa001 if value & 1 else 0)
    return struct.pack('<H', value)

def open_port():
    port = os.open(DEVICE, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        fcntl.flock(port, fcntl.LOCK_EX | fcntl.LOCK_NB)
        tty.setraw(port)
        a = t.tcgetattr(port)
        a[2] = t.CS8 | t.CLOCAL | t.CREAD
        # Format serial 8N1
        a[4] = a[5] = getattr(t, 'B' + str(BAUD))
        t.tcsetattr(port, t.TCSANOW, a)
        time.sleep(0.1)
        return port
    except BaseException:
        os.close(port)
        raise

def receive(size, deadline):
    data = bytearray()
    while len(data) < size:
        left = deadline - time.monotonic()
        if left <= 0 or not select.select([fd], [], [], left)[0]:
            raise TimeoutError('Timeout RTU')
        part = os.read(fd, size - len(data))
        if not part:
            raise OSError('Serial terputus')
        data.extend(part)
    return bytes(data)

def exchange(unit, pdu):
    global fd
    fc = pdu[0]
    def error(code):
        return bytes([fc | 128, code])

    if not 1 <= unit <= 247:
        return error(10)
    limits = {1: 2000, 2: 2000, 3: 125, 4: 125, 15: 1968, 16: 123}
    if fc not in (1, 2, 3, 4, 5, 6, 15, 16):
        return error(1)
    if len(pdu) < 5 or (fc < 15 and len(pdu) != 5):
        return error(3)
    address, count = struct.unpack('>HH', pdu[1:5])
    if fc in limits:
        if not 1 <= count <= limits[fc]:
            return error(3)
        if address + count > 65536:
            return error(2)
        size = (count + 7) // 8 if fc in (1, 2, 15) else count * 2
        if fc >= 15 and (len(pdu) != 6 + size or pdu[5] != size):
            return error(3)
    if fc == 5 and count not in (0, 0xff00):
        return error(3)

    frame = bytes([unit]) + pdu
    frame += crc(frame)
    with lock:
        try:
            if fd is None:
                fd = open_port()
            time.sleep(max(0.002, 42 / BAUD))
            t.tcflush(fd, t.TCIFLUSH)
            if os.write(fd, frame) != len(frame):
                raise OSError('Pengiriman tidak lengkap')
            deadline = time.monotonic() + TIMEOUT + 12 * len(frame) / BAUD
            head = receive(3, deadline)
            if head[0] != unit or head[1] not in (fc, fc | 128):
                raise ValueError('ID atau fungsi tidak sesuai')
            if head[1] & 128:
                remaining = 2
            elif fc <= 4:
                if head[2] != size:
                    raise ValueError('Panjang respons tidak sesuai')
                remaining = size + 2
            else:
                remaining = 5
            reply = head + receive(remaining, deadline)
            if crc(reply[:-2]) != reply[-2:]:
                raise ValueError('CRC salah')
            if fc > 4 and head[1] == fc and reply[1:-2] != pdu[:5]:
                raise ValueError('Konfirmasi tulis tidak sesuai')

            print("5T|%s" % datetime.datetime.now(), flush=True)
            return reply[1:-2]
        except (TimeoutError, ValueError) as exc:
            print(unit, exc, flush=True)
            time.sleep(0.1)
            return error(11)
        except (OSError, t.error) as exc:
            print(DEVICE, exc, flush=True)
            if fd is not None:
                os.close(fd)
                fd = None
            return error(10)

class Client(socketserver.StreamRequestHandler):
    timeout = 120

    def handle(self):
        try:
            while True:
                header = self.rfile.read(7)
                if len(header) != 7:
                    return
                tx, protocol, length, unit = struct.unpack('>HHHB', header)
                if protocol or not 2 <= length <= 254:
                    return
                pdu = self.rfile.read(length - 1)
                if len(pdu) != length - 1:
                    return
                response = exchange(self.server.slave, pdu)  # Unit ID TCP dikembalikan ke client
                self.wfile.write(struct.pack('>HHHB', tx, 0, len(response)+1, unit) + response)
        except OSError:
            return

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

def routes(pairs):
    result = {}
    for key, port in pairs:
        slave = int(key)
        if not 1 <= slave <= 247 or slave in result:
            raise ValueError(f"ID salah atau duplikat: {key}")
        if type(port) is not int or not 1 <= port <= 65535 or port == 1502 or port in result.values():
            raise ValueError(f"Port salah, duplikat atau dicadangkan: {port}")
        result[slave] = port
    return result


def main():
    mapping = json.loads(CONFIG.read_text(), object_pairs_hook=routes)
    if not isinstance(mapping, dict) or not mapping:
        raise ValueError('Isi devices.json dengan pasangan ID dan port')
    with ExitStack() as stack:
        servers = []
        for slave, port in mapping.items():
            server = stack.enter_context(Server((HOST, port), Client))
            server.slave = slave
            servers.append(server)
        for server in servers:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            print(f"TCP {HOST}:{server.server_address[1]} -> {DEVICE} ID {server.slave}", flush=True)
        # threading.Event().wait()
        while True:
            print("5T|%s" % datetime.datetime.now(), flush=True)
            time.sleep(1)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc))
