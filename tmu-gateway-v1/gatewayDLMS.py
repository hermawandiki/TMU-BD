import asyncio, datetime, sys, time, serial
from gurux_dlms import GXDLMSClient, GXReplyData, GXByteBuffer
from gurux_dlms.objects import GXDLMSRegister
from pymodbus.datastore import ModbusSequentialDataBlock, ModbusSlaveContext, ModbusServerContext
from pymodbus.server import StartAsyncTcpServer

debugMsg = False
infoMsg = True
DEVICE = "/dev/ttyUSB0"
BAUD = 9600
PORT = 1515
ser = None
client1 = None

OBIS = {
    0: "1.0.32.7.0.255",  # L1 Voltage
    1: "1.0.52.7.0.255",  # L2 Voltage
    2: "1.0.72.7.0.255",  # L3 Voltage
    3: "1.0.31.7.0.255",  # L1 Current
    4: "1.0.51.7.0.255",  # L2 Current
    5: "1.0.71.7.0.255",  # L3 Current
    6: "1.0.91.7.0.255",  # Neutral Current
    7: "1.0.21.7.0.255",  # L1 Active power
    8: "1.0.41.7.0.255",  # L2 Active power
    9: "1.0.61.7.0.255",  # L3 Active power
    10: "1.0.1.7.0.255",  # Total Active power
    11: "1.0.23.7.0.255",  # L1 Reactive power
    12: "1.0.43.7.0.255",  # L2 Reactive power
    13: "1.0.63.7.0.255",  # L3 Reactive power
    14: "1.0.3.7.0.255",  # Total Reactive power
    15: "1.0.29.7.0.255",  # L1 Apparent power
    16: "1.0.49.7.0.255",  # L2 Apparent power
    17: "1.0.69.7.0.255",  # L3 Apparent power
    18: "1.0.9.7.0.255",  # Total Apparent power
    19: "1.0.33.7.0.255",  # L1 Power factor
    20: "1.0.53.7.0.255",  # L2 Power factor
    21: "1.0.73.7.0.255",  # L3 Power factor
    22: "1.0.13.7.0.255",  # Total Power factor
    23: "1.0.14.7.0.255",  # Supply frequency
    24: "1.0.1.8.0.255",  # Total import Active energy
    25: "1.0.3.8.0.255",  # Total import Reactive energy
}
registers = {}

def request(packets):
    if isinstance(packets, (bytes, bytearray)):
        packets = [packets]
    reply = GXReplyData()
    deadline = time.monotonic() + 10
    for packet in packets:
        reply.clear()
        buffer = GXByteBuffer()
        ser.write(bytes(packet))
        while True:
            if time.monotonic() >= deadline:
                if infoMsg: print("2D|DLMS timeout")
                raise TimeoutError("DLMS timeout")
            data = ser.read(ser.in_waiting or 1)
            if not data:
                if infoMsg: print("2D|Meter no response")
                raise TimeoutError("Meter no response")
            buffer.set(data)
            if client1.get_data(buffer, reply):
                if reply.error:
                    if infoMsg: print(f"2D|DLMS error: {reply.error}")
                    raise RuntimeError(f"DLMS error: {reply.error}")
                if reply.is_more_data():
                    ser.write(bytes(client1.receiver_ready(reply.more_data)))
                    buffer = GXByteBuffer()
                    continue
                break
    return reply

def read(obj, attribute):
    reply = request(client1.read(obj, attribute))
    value = client1.update_value(obj, attribute, reply.value)

    if attribute == 2:
        if isinstance(value, int):
            return int(value)
        elif isinstance(value, float):
            return float(value)

    return value
        
def init_registers():
    registers.clear()
    for i, obis in OBIS.items():
        obj = GXDLMSRegister(obis)
        read(obj, 3)  # Scaler dan unit dari meter
        registers[i] = obj

def read_all_data():
    outputData = [0] * len(OBIS)
    for i in OBIS:
        outputData[i] = read(registers[i], 2)
    return outputData

def unsigned32bit(value):
    if not 0 <= value < 2**32: raise ValueError("Out of bounds UInt32")
    high_register = (value >> 16) & 0xFFFF
    low_register = value & 0xFFFF
    return high_register, low_register

def signed32bit(value):
    if not -2**31 <= value < 2**31: raise ValueError("Out of bounds Int32")
    if value < 0:
        value = (1 << 32) + value
    high_register = (value >> 16) & 0xFFFF
    low_register = value & 0xFFFF
    return high_register, low_register

def unsigned16bit(value):
    if not 0 <= value < 2**16: raise ValueError("Out of bounds UInt16")
    return value & 0xFFFF

def signed16bit(value):
    if not (-32768 <= value <= 32767):
        raise ValueError(f"Out of bounds signed 16-bit: {value}")
    if value < 0:
        value = (1 << 16) + value
    return value & 0xFFFF

def dataStore(data):
    storage = [0] * 43
    for i in range(0, 3):  # Voltage
        storage[i*2+1], storage[i*2] = unsigned32bit(round(data[i]*10))
    for i in range(3, 7):  # Current
        storage[i+3] = unsigned16bit(round(data[i]*10))
    for i in range(7, 15):  # Active dan reactive power
        j = 10 + (i-7)*2
        storage[j+1], storage[j] = signed32bit(round(data[i]*10))
    for i in range(15, 19):  # Apparent power
        j = 26 + (i-15)*2
        storage[j+1], storage[j] = unsigned32bit(round(data[i]*10))
    for i in range(19, 23):  # Power factor
        storage[i+15] = signed16bit(round(data[i]*100))
    storage[38] = unsigned16bit(round(data[23]*100))  # Frequency
    for i in range(24, 26):  # Energy
        j = 39 + (i-24)*2
        storage[j+1], storage[j] = unsigned32bit(round(data[i]*10))
    return storage

def gatherValues():
    global ser, client1
    if ser is None:
        if infoMsg: print("2D|Opening serial port", flush=True)
        ser = serial.Serial(DEVICE, BAUD, timeout=3, write_timeout=3, exclusive=True)
        client1 = GXDLMSClient(True)
        client1.client_address = 16
        client1.server_address = 1
        if infoMsg: print("2D|Initializing DLMS", flush=True)
        reply = request(client1.snrm_request())
        client1.parse_ua_response(reply.data)
        reply = request(client1.aarq_request())
        client1.parse_aare_response(reply.data)
        init_registers()
    return dataStore(read_all_data())

class DLMSContext(ModbusSlaveContext):
    ready = False
    def validate(self, fc_as_hex, address, count=1):
        return self.ready and fc_as_hex == 3 and super().validate(fc_as_hex, address, count)

store = DLMSContext(hr=ModbusSequentialDataBlock(1, [0]*43))
context = ModbusServerContext(slaves=store, single=True)

async def update_register_values():
    global ser
    if infoMsg: print("2D|Initialize DLMS", flush=True)
    while True:
        start_time = time.monotonic()
        try:
            new_values = await asyncio.to_thread(gatherValues)
            store.setValues(3, 0, new_values)
            store.ready = True
            # print(new_values)
            # if debugMsg: print("2D|Data: %s" % new_values)
        except Exception as e:
            store.ready = False
            if infoMsg: print("2D|DLMS error: %s" % e)
            if ser is not None:
                ser.close()
                ser = None

        cycleTime = round(time.monotonic() - start_time, 4)
        if debugMsg: print("2D|Cycle time %s" % cycleTime)
        print("2T|%s" % datetime.datetime.now())
        sys.stdout.flush()
        await asyncio.sleep(2)

async def run_server():
    await asyncio.gather(
        update_register_values(),
        StartAsyncTcpServer(context, address=("0.0.0.0", PORT))
    )

if __name__ == "__main__":
    try:
        asyncio.run(run_server())
    except KeyboardInterrupt:
        pass
    finally:
        if ser is not None:
            ser.close()
