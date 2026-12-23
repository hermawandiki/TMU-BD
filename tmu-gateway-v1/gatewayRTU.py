from pathlib import Path
from contextlib import ExitStack
import json, fcntl, os, select, socketserver, struct, threading, tty, time, datetime
import termios as t

DEVICE = "/dev/ttyACM0"
BAUD = 9600
TIMEOUT = 1.0
COOLDOWN = 10.0
BATAS_ANTRE = 5.0
offline = {}
WATCHDOG_TIMEOUT = 10.0
rtu_start = None
HOST = "0.0.0.0"
CONFIG = Path(__file__).with_name("devices.json")

lock = threading.Lock()
fd = None

debugMsg = False
infoMsg = True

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
            if infoMsg == True: print("1D|Serial disconnected")
            raise OSError('Serial disconnected')
        data.extend(part)
    return bytes(data)

def receive_reply(unit, pdu, deadline):
    # Baca satu frame utuh. Balasan lama milik ID lain tidak boleh
    # menggagalkan transaksi ini atau memperpanjang batas waktunya.
    fc = pdu[0]
    while True:
        head = receive(3, deadline)
        fungsi = head[1]
        if fungsi & 128:
            remaining = 2
        elif fungsi in (1, 2, 3, 4) and 1 <= head[2] <= 250:
            remaining = head[2] + 2
        elif fungsi in (5, 6, 15, 16):
            remaining = 5
        else:
            raise ValueError("Invalid RTU header")

        reply = head + receive(remaining, deadline)
        if crc(reply[:-2]) != reply[-2:]:
            raise ValueError("Wrong CRC")
        if head[0] != unit or fungsi not in (fc, fc | 128):
            if infoMsg:
                print(f"1D|Ignoring reply ID {head[0]} FC {fungsi}, waiting for ID {unit} FC {fc}", flush=True)
            continue
        if fungsi == fc:
            if fc <= 4:
                count = int.from_bytes(pdu[3:5], "big")
                size = (count + 7) // 8 if fc <= 2 else count * 2
                if head[2] != size:
                    raise ValueError("Response length mismatch")
            elif reply[1:-2] != pdu[:5]:
                raise ValueError("Confirmation write mismatch")
        return reply[1:-2]


def exchange(unit, pdu):
    global fd, rtu_start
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
    if time.monotonic() < offline.get(unit, 0):
        return error(11)
    if not lock.acquire(timeout=BATAS_ANTRE):
        return error(6)
    try:
        # Request yang sudah mengantre sebelum timeout juga harus dilewati.
        if time.monotonic() < offline.get(unit, 0):
            return error(11)
        rtu_start = time.monotonic()
        try:
            if fd is None:
                fd = open_port()
            time.sleep(max(0.002, 42 / BAUD))
            t.tcflush(fd, t.TCIFLUSH)
            if os.write(fd, frame) != len(frame):
                if infoMsg == True: print("1D|Incomplete transmission")
                raise OSError('Incomplete transmission')
            deadline = time.monotonic() + TIMEOUT + 12 * len(frame) / BAUD
            response = receive_reply(unit, pdu, deadline)
            if offline.pop(unit, None) is not None and infoMsg:
                print(f"1D|ID {unit} responding again", flush=True)
            return response
        except (TimeoutError, ValueError) as exc:
            if isinstance(exc, TimeoutError):
                offline[unit] = time.monotonic() + COOLDOWN
            if infoMsg:
                print(f"1D|ID {unit} FC {fc} address {address}: {exc}", flush=True)
            # Jeda pemulihan sebelum buffer input dibersihkan pada request berikutnya.
            time.sleep(0.1)
            return error(11)
        except (OSError, t.error) as exc:
            if infoMsg == True: print(DEVICE, exc, flush=True)
            if fd is not None:
                os.close(fd)
                fd = None
            return error(10)
    finally:
        rtu_start = None
        lock.release()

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
                response = exchange(self.server.slave, pdu)
                # if infoMsg == True: print(f"1D|Response: {response}")
                self.wfile.write(struct.pack('>HHHB', tx, 0, len(response)+1, unit) + response)
        except OSError:
            return

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def service_actions(self):
        self.last_loop = time.monotonic()

def routes(pairs):
    result = {}
    for key, port in pairs:
        slave = int(key)
        if not 1 <= slave <= 247 or slave in result:
            if infoMsg == True: print(f"1D|Invalid or duplicate ID: {key}")
            raise ValueError(f"Invalid or duplicate ID: {key}")
        if type(port) is not int or not 1 <= port <= 65535 or port == 1502 or port in result.values():
            if infoMsg == True: print(f"1D|Invalid, duplicate, or reserved port: {port}")
            raise ValueError(f"Invalid, duplicate, or reserved port: {port}")
        result[slave] = port
    return result


def main():
    mapping = json.loads(CONFIG.read_text(), object_pairs_hook=routes)
    if not isinstance(mapping, dict) or not mapping:
        if infoMsg == True: print("1D|Fill devices.json with ID and port pairs")
        raise ValueError('Fill devices.json with ID and port pairs')
    with ExitStack() as stack:
        servers = []
        for slave, port in mapping.items():
            server = stack.enter_context(Server((HOST, port), Client))
            server.slave = slave
            servers.append(server)
        for server in servers:
            server.last_loop = time.monotonic()
            server.thread = threading.Thread(target=server.serve_forever, daemon=True)
            server.thread.start()
            if infoMsg == True: print(f"1D|TCP {HOST}:{server.server_address[1]} -> {DEVICE} ID {server.slave}", flush=True)
        start_time = time.monotonic()
        if infoMsg == True: print("1D|Gateway is running", flush=True)
        while True:
            now = time.monotonic()
            for server in servers:
                if not server.thread.is_alive() or now - server.last_loop > WATCHDOG_TIMEOUT:
                    if infoMsg == True: print(f"1D|TCP listener {server.server_address[1]} is dead or stuck", flush=True)
                    raise RuntimeError(f"TCP listener {server.server_address[1]} is dead or stuck")

            mulai = rtu_start
            if mulai is not None and now - mulai > WATCHDOG_TIMEOUT:
                if infoMsg == True: print("1D|RTU transaction is stuck", flush=True)
                raise RuntimeError("RTU transaction is stuck")

            print("1T|%s" % datetime.datetime.now(), flush=True)
            time.sleep(1)
            now = time.monotonic()
            if debugMsg: print("1D|Cycle time %.4f" % (now - start_time), flush=True)
            start_time = now

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"1D|{exc}", flush=True)
        print("1D|Restart", flush=True)
        raise SystemExit(1)
