import time, serial
from gurux_dlms import GXDLMSClient, GXReplyData, GXByteBuffer
from gurux_dlms.objects import GXDLMSRegister

registers = [
    GXDLMSRegister("1.0.32.7.0.255"), #VAN
    GXDLMSRegister("1.0.52.7.0.255"), #VBN
    GXDLMSRegister("1.0.72.7.0.255"), #VCN
]

client = GXDLMSClient(True)
client.client_address = 16
client.server_address = 1

ser = serial.Serial("/dev/ttyUSB0", 9600, timeout=3)

def request(packets):
    if isinstance(packets, (bytes, bytearray)):
        packets = [packets]
    reply = GXReplyData()
    
    for packet in packets:
        reply.clear()
        buffer = GXByteBuffer()
        ser.write(bytes(packet))
        while True:
            data = ser.read(ser.in_waiting or 1)
            if not data:
                raise TimeoutError("Meter no respon")
            buffer.set(data)
            
            if client.get_data(buffer, reply):
                if reply.error:
                    raise RuntimeError(f"DLMS error: {reply.error}")
                break
    return reply

def read(obj, attribute):
    reply = request(client.read(obj, attribute))
    return client.update_value(obj, attribute, reply.value)

try:
    reply = request(client.snrm_request())
    client.parse_ua_response(reply.data)
    
    reply = request(client.aarq_request())
    client.parse_aare_response(reply.data)
    
    for obj in registers:
        read(obj, 3)
    while True:
        VAN = read(registers[0], 2)
        VBN = read(registers[1], 2)
        VCN = read(registers[2], 2)
        
        print(VAN, ", ", VBN, ", ", VCN)
        time.sleep(1)

except KeyboardInterrupt:
    pass
finally:
    try:
        request(client.disconnect_request())
    except Exception:
        pass
    ser.close()