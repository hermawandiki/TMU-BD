import tkinter as tk
import tkinter.font as tkfont
from pymodbus.client import ModbusTcpClient
import time, datetime, sys, random, subprocess, threading, inspect

HOST = "127.0.0.1"
EDMCR_PORT, EDMCR_ID = 1513, 13
ADAM_PORT, ADAM_ID = 1514, 14
POLL = 1
TIMEOUT = 10
# PyModbus 3.8.6 memakai slave, 3.11.4 memakai device_id.
ID_KEY = "device_id" if "device_id" in inspect.signature(ModbusTcpClient.read_coils).parameters else "slave"

debugMsg = False
infoMsg = True
exhibitStat = False

try:
    import smbus2
    from PIL import Image, ImageDraw, ImageFont
    oled_bus = smbus2.SMBus(1)
except Exception:
    oled_bus = None

def oled_cmd(cmd):
    if oled_bus: oled_bus.write_byte_data(0x3C, 0x00, cmd)

def oled_init():
    if not oled_bus: return
    for c in [0xAE, 0x00, 0x10, 0x40, 0x81, 0xCF, 0xA1, 0xC8, 0xA6,
              0xA8, 0x3F, 0xD3, 0x00, 0xD5, 0x80, 0xD9, 0xF1, 0xDA,
              0x12, 0xDB, 0x40, 0x20, 0x00, 0x8D, 0x14, 0xAF]:
        oled_cmd(c)

def oled_show(image):
    if not oled_bus: return
    image = image.rotate(180)
    oled_cmd(0x21); oled_cmd(0); oled_cmd(127)
    oled_cmd(0x22); oled_cmd(0); oled_cmd(7)
    pix = list(image.getdata())
    buf = []
    for page in range(8):
        for col in range(128):
            byte = 0
            for bit in range(8):
                if pix[(page * 8 + bit) * 128 + col]:
                    byte |= (1 << bit)
            buf.append(byte)
    for i in range(0, len(buf), 16):
        oled_bus.write_i2c_block_data(0x3C, 0x40, buf[i:i+16])

def oled_print(teks: str):
    if not oled_bus: return
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 10)
    except:
        font = ImageFont.load_default()
    img = Image.new("1", (128, 64))
    draw = ImageDraw.Draw(img)
    for i, row in enumerate(teks.splitlines()):
        draw.text((0, i * 12), row, font=font, fill=255)
    oled_show(img)

def get_local_ip(interface):
    try:
        result = subprocess.check_output(
            ["ip", "-4", "-o", "addr", "show", "dev", interface],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=3
        )
        return result.split()[3].split("/")[0]
    except (OSError, subprocess.SubprocessError, IndexError):
        return None

def signedInt16Handler(data):
    return data - 65536 if data >= 32768 else data

def readEDMCR(client):
    if exhibitStat:
        oilTemp = random.randint(400, 550) / 10
        oilPressure = random.randint(100, 300) / 1000
        oilStat = random.randint(1,3)
        return oilTemp, oilPressure, oilStat, 4
    else:
        response = client.read_holding_registers(0x1301, count=4, **{ID_KEY: EDMCR_ID})
        if response.isError():
            raise RuntimeError(str(response))
        DMCRval = response.registers
        oilTemp = signedInt16Handler(DMCRval[1]) / 10
        oilPressure = signedInt16Handler(DMCRval[0]) / 1000
        # Status 1 = trip, 2 = alarm, 3 = normal sesuai data_handler.py.
        oilStat = 1 if DMCRval[3] == 1 else 2 if DMCRval[3] <= 3 else 3
        return oilTemp, oilPressure, oilStat, DMCRval[3]

def readADAM(client):
    if exhibitStat:
        return [bool(random.getrandbits(1)) for _ in range(16)]
    else:
        response = client.read_coils(0, count=16, **{ID_KEY: ADAM_ID})
        if response.isError():
            raise RuntimeError(str(response))
        if len(response.bits) < 16:
            raise ValueError("Incomplete coil data")
        return response.bits[:16]

class DataStream:
    def __init__(self):
        self.stop = threading.Event()
        self.data = {}
        
        if exhibitStat:
            print("3D|Demo mode - Modbus TCP disabled", flush=True)
            threading.Thread(target=self.demo, daemon=True).start()
            return
            
        # Tiap perangkat memiliki koneksi sendiri. Tkinter tidak menunggu TCP.
        for name, port, read in (("EDMCR", EDMCR_PORT, readEDMCR),
                                 ("ADAM", ADAM_PORT, readADAM)):
            threading.Thread(target=self.poll, args=(name, port, read), daemon=True).start()
    
    def demo(self):
        while not self.stop.is_set():
            now = time.monotonic()
            clock = time.strftime("%H:%M:%S")
            self.data["EDMCR"] = (now, clock, readEDMCR(None))
            self.data["ADAM"] = (now, clock, readADAM(None))
            self.stop.wait(POLL)
    
    def poll(self, name, port, read):
        client = ModbusTcpClient(HOST, port=port, timeout=TIMEOUT, retries=0)
        last_error = None
        try:
            while not self.stop.is_set():
                try:
                    if not client.connected and not client.connect():
                        raise ConnectionError("Gateway disconnected")
                    values = read(client)
                    if last_error and infoMsg:
                        print(f"3D|{name} reconnected", flush=True)
                    last_error = None
                    if debugMsg: print(f"3D|{name} {values}", flush=True)
                except Exception as e:
                    values = None
                    client.close()
                    if infoMsg and str(e) != last_error:
                        print(f"3D|{name} {e}", flush=True)
                    last_error = str(e)
                self.data[name] = (time.monotonic(), time.strftime("%H:%M:%S"), values)
                self.stop.wait(POLL)
        finally:
            client.close()

    def get_data(self, name):
        sample = self.data.get(name)
        if sample is None:
            return "Connecting...", None
        stamp, clock, values = sample
        if values is None or time.monotonic() - stamp > TIMEOUT + POLL + 1:
            return "Offline", None
        return "Online  " + clock, values

    def get_snapshot(self):
        return self.get_data("EDMCR"), self.get_data("ADAM")

class DisplayGUI:
    def __init__(self, root):
        if infoMsg == True: print("3D|Initialize program")
        self.root = root
        self.root.title("TMU Display")

        self.root.attributes('-fullscreen', True)
        self.root.bind('<Escape>', self.exitEsc)

        width = self.root.winfo_screenwidth()
        height = self.root.winfo_screenheight()
        self.screen_size = (width, height)
        self.root.geometry(f"{width}x{height}+0+0")
        self.root.attributes("-topmost", True)
        self.ds = DataStream()

        self.root.protocol("WM_DELETE_WINDOW", self.exitEsc)
        if oled_bus:
            try:
                oled_init()
                oled_print(f"TMU BAMBANG DJAJA\nETH0: {get_local_ip('eth0')}\nETH1: {get_local_ip('eth1')}")
            except OSError as e:
                if infoMsg: print(f"3D|OLED {e}", flush=True)

        self.font = "DejaVu Sans" if "DejaVu Sans" in tkfont.families() else "Helvetica"
        self.root.configure(bg="#C0C0C0")
        self.canvas = tk.Canvas(root, borderwidth=0,
                                bg="#C0C0C0", highlightthickness=0)
        self.resize(width, height)
        self.root.bind("<Configure>", self.on_resize, add="+")
        self.canvas.bind("<Button-1>", self.on_click)

        if infoMsg: print("3D|Start Loop")
        self.start_time = time.monotonic()
        self.update_loop()

    def on_resize(self, event):
        if event.widget is self.root and min(event.width, event.height) > 50:
            self.resize(event.width, event.height)

    def resize(self, width, height):
        # Gunakan ukuran area klien Tk, sisakan 8 piksel di setiap sisi.
        margin = 8
        w, h = width - 2*margin, height - 2*margin
        self.scale_x, self.scale_y = w/800, h/480
        self.scale = min(self.scale_x, self.scale_y)
        self.canvas.place(x=margin, y=margin, width=w, height=h)
        self.updatePages(self.ds.get_snapshot())

    def exitEsc(self, event=None):
        self.ds.stop.set()
        self.root.attributes('-fullscreen', False)
        self.root.destroy()

    def on_click(self, event):
        if 706 <= event.x/self.scale_x <= 778 and 12 <= event.y/self.scale_y <= 50:
            self.exitEsc()

    def updatePages(self, snapshot):
        (edmcr, oil), (adam, bits) = snapshot
        c = self.canvas
        c.delete("all")
        s = self.scale
        navy, muted, blue = "#102c46", "#476177", "#1267ab"

        def text(x, y, value, size=14, color=navy, bold=False, anchor="w"):
            pixels = max(1, round(size*s))
            style = "bold" if bold else "normal"
            item = c.create_text(x*s, y*s, text=value, fill=color, anchor=anchor,
                                 font=(self.font, -pixels, style))
            # Font pengganti di Raspberry Pi dapat memiliki lebar berbeda.
            while pixels > 7:
                left, _, right, _ = c.bbox(item)
                if left >= 1 and right < 800*s-1:
                    break
                pixels -= 1
                c.itemconfigure(item, font=(self.font, -pixels, style))

        def box(x, y, w, h, color, r=10):
            points = [x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,
                      x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y]
            c.create_polygon([v*s for v in points], smooth=True, fill=color, outline="")

        def line(points, color, width=2):
            c.create_line([v*s for v in points], fill=color, width=width*s,
                          joinstyle="round", capstyle="round")

        def dot(x, y, r, color):
            c.create_oval((x-r)*s,(y-r)*s,(x+r)*s,(y+r)*s,fill=color,outline="")

        def section(y, title, state):
            text(24,y,title,17,navy,True)
            online = state.startswith("Online")
            color = navy if online else "#bd303b" if state == "Offline" else muted
            label = "Connected   " + state.split()[-1] if online else (
                "Disconnected" if state == "Offline" else "Connecting…")
            dot(580,y,5,color)
            text(593,y,label,14,color,True)

        # Judul dan jam sistem
        c.create_rectangle(0,0,800*s,62*s,fill=navy,outline="")
        line([24,32,33,32,39,18,46,44,52,28,56,32,64,32],"#56e2c5",3)
        text(78,31,"Transformer Monitoring Unit",22,"white",True)
        text(686,31,time.strftime("%d/%m/%Y    %H:%M:%S"),15,"#e1eff9",False,"e")
        box(706,12,72,38,"#bd303b",8)
        text(742,31,"Exit",14,"white",True,"center")

        section(91,"e-DMCR",edmcr)
        temp, press, level, raw = oil if oil is not None else (None,)*4
        status = {1:"Trip",2:"Alarm",3:"Normal"}.get(level,"—")
        warn = {1:"#be2436",2:"#995000",3:blue}.get(level,muted)
        for i, name in enumerate(("Oil Temperature","Oil Pressure","Oil Level")):
            x = 24 + i*255
            bg = {1:"#ffe6e8",2:"#fff0d5"}.get(level,"white") if i==2 else "white"
            box(x,114,242,125,"#d8e2ea")
            box(x,112,242,125,bg)
            color = warn if i==2 else "#1267ab"
            text(x+46,137,name,16,muted,True)
            a=x+25
            if i==0:
                box(a-4,126,8,18,color,4)
                box(a-2,128,4,12,bg,2)
                dot(a,143,6,color)
                line([a,134,a,142],color)
            elif i==1:
                dot(a,137,10,color)
                dot(a,137,8,bg)
                line([a,138,a+5,133],color)
                dot(a,138,2,color)
            else:
                c.create_polygon(a*s,125*s,(a-8)*s,138*s,(a+8)*s,138*s,fill=color)
                dot(a,138,8,color)
            value = (f"{temp:.1f}" if i==0 else f"{press:.3f}") if oil else "—"
            if i==2:
                text(x+17,177,status,34,warn,True)
                detail = {1:"Very Low",2:"Low",3:"Normal"}.get(level)
                note = f"{detail}" if oil else "Data unavailable"
            else:
                text(x+17,186,value,34 if len(value)<7 else 30,navy,True)
                text(x+224,190,("°C","bar")[i],19,muted,True,"e")
                note = "" if oil else "Data unavailable"
            if note:
                text(x+17,217,note,12,muted)

        section(267,"DI Status",adam)
        # Setiap kotak menampilkan alamat coil dan status aktual.
        for i in range(16):
            x, y = 24+(i%8)*95, 291+(i//8)*87
            bit = bits[i] if bits is not None else None
            box(x,y,87,77,blue if bit else "white",8)
            text(x+43.5,y+21,f"DI {i:02d}",13,"#cefff5" if bit else muted,True,"center")
            text(x+43.5,y+51,"—" if bit is None else "ON" if bit else "OFF",
                 18,"white" if bit else muted,True,"center")
        # Sesuaikan posisi dan bidang, ukuran huruf tetap proporsional.
        c.scale("all", 0, 0, self.scale_x/s, self.scale_y/s)

    def update_loop(self):
        # Beberapa desktop tidak langsung mengubah jendela saat resolusi berganti.
        screen = (self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        if screen != self.screen_size and min(screen) > 50:
            self.screen_size = screen
            self.root.geometry(f"{screen[0]}x{screen[1]}+0+0")
            self.root.attributes("-fullscreen", True)
        self.updatePages(self.ds.get_snapshot())
        self.root.lift()
        self.root.attributes("-topmost", True)

        # Durasi satu siklus GUI, termasuk interval root.after().
        now = time.monotonic()
        cycleTime = round(now - self.start_time, 4)
        self.start_time = now
        if debugMsg: print("3D|Cycle time %s" % cycleTime)
        print("3T|%s" % datetime.datetime.now())
        sys.stdout.flush()
        
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(1000, self.update_loop)

if __name__ == "__main__":
    root = tk.Tk()
    app = DisplayGUI(root)
    root.mainloop()
