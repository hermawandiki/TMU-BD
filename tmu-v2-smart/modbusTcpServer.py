import asyncio
import signal
from pymodbus.datastore import ModbusSequentialDataBlock, ModbusSlaveContext, ModbusServerContext
from pymodbus.server import StartAsyncTcpServer
from pymodbus.device import ModbusDeviceIdentification
import logging
import tkinter as tk
from tkinter.scrolledtext import ScrolledText
import mysql.connector
import datetime, sys
from toolboxTMU import efficiencyParser

debugMsg = False
infoMsg = True

db = mysql.connector.connect(
    host = "localhost",
    user = "client",
    passwd = "raspi",
    database= "iot_trafo_client")

if infoMsg == True: print("4D|Initialize program")

def unsigned32bit(value):
    if not 0 <= value <= 4294967295:
        raise ValueError("Out of range U32")
    return (value >> 16) & 0xFFFF, value & 0xFFFF

def signed32bit(value):
    if not -2147483648 <= value <= 2147483647:
        raise ValueError("Out of range S32")
    return (value >> 16) & 0xFFFF, value & 0xFFFF

def unsigned16bit(value):
    if not 0 <= value <= 65535:
        raise ValueError("Out of range U16")
    return value & 0xFFFF

def signed16bit(value):
    if not -32768 <= value <= 32767:
        raise ValueError("Out of range S16")
    return value & 0xFFFF

def dataStore(data):
    storage = [0]*81
    # print(data)
    #Voltage
    for i in range(0, 6): 
        data[i] = round(data[i]*10)
        storage[i*2 + 1], storage[i*2] = unsigned32bit(data[i])
    #Current
    for i in range(6, 11):
        data[i] = round(data[i]*10)
        storage[i+6] = unsigned16bit(data[i])
    #THD V & I
    for i in range(11, 17):
        data[i] = round(data[i]*100)
        storage[i+6] = unsigned16bit(data[i])
    #P & Q
    for i in range(0, 8): 
        data[i+17] = round(data[i+17]*10)
        storage[i*2 + 24], storage[i*2 + 23] = signed32bit(data[i+17])    
    #S
    for i in range(0, 4): 
        data[i+25] = round(data[i+25]*10)
        storage[i*2 + 40], storage[i*2 + 39] = unsigned32bit(data[i+25])
    #PF
    for i in range(29, 33):
        data[i] = round(data[i]*100)
        storage[i + 18] = signed16bit(data[i])
    #Freq
    data[33] = round(data[33]*100)
    storage[51] = unsigned16bit(data[33])
    #KWH
    for i in range(0, 2): 
        data[i+34] = round(data[i+34]*10)
        storage[i*2 + 53], storage[i*2 + 52] = unsigned32bit(data[i+34])
    #Busbar
    for i in range(36, 43):
        data[i] = round(data[i]*100)
        storage[i + 20] = signed16bit(data[i])
    #Pressure
    data[43] = round(data[43]*1000)
    storage[63] = signed16bit(data[43])
    #Level
    storage[64] = unsigned16bit(data[44])
    #kRATED A
    storage[65] = unsigned16bit(data[45])
    #derating A
    data[46] = round(data[46]*100)
    storage[66] = unsigned16bit(data[46])
    #kRATED B
    storage[67] = unsigned16bit(data[47])
    #derating B
    data[48] = round(data[48]*100)
    storage[68] = unsigned16bit(data[48])
    #kRATED A
    storage[69] = unsigned16bit(data[49])
    #derating A
    data[50] = round(data[50]*100)
    storage[70] = unsigned16bit(data[50])
    #H2ppm
    storage[71] = unsigned16bit(data[51])
    #Moisture ppm
    storage[72] = unsigned16bit(data[52])
    #Gap Voltage
    for i in range(0, 3): 
        data[i+53] = round(data[i+53]*10)
        storage[i*2 + 74], storage[i*2 + 73] = unsigned32bit(data[i+53])
    #Efficiency
    data[56] = round(data[56]*100)
    storage[79] = unsigned16bit(data[56])
    return storage

def gatherValues():
    cursor = db.cursor()
    sql = "SELECT * FROM reading_data ORDER BY data_id DESC LIMIT 1"
    cursor.execute(sql)
    # result = cursor.fetchall()
    # listResult = list(result[0])
    result = cursor.fetchone()
    if result is None:
        cursor.close()
        db.commit()
        return None
    listResult = list(result)
    listResult.pop(0)
    listResult.pop(0)

    cursor.execute("""
        SELECT ratedPower, ratedCurrentLowVoltage, noLoadLoss, fullLoadLoss
        FROM transformer_data
    """)
    param = cursor.fetchone()

    cursor.execute("""
        SELECT Iavg
        FROM reading_data
        ORDER BY data_id DESC
        LIMIT 1
    """)
    Iavg = cursor.fetchone()
    if param is None or Iavg is None:
        cursor.close()
        db.commit()
        return None

    inputArg = [*param, Iavg[0]]
    efficiency = efficiencyParser(inputArg)
    listResult.append(efficiency)

    db.commit()
    # print(listResult)
    return dataStore(listResult)

# Konfigurasi logging
logging.basicConfig()
log = logging.getLogger()

# Membuat blok data dengan 20 parameter acak
values = [0 for _ in range(99)]
store = ModbusSlaveContext(
    di=ModbusSequentialDataBlock(0, values),
    co=ModbusSequentialDataBlock(0, values),
    hr=ModbusSequentialDataBlock(0, values),
    ir=ModbusSequentialDataBlock(0, values)
)
context = ModbusServerContext(slaves=store, single=True)

# Fungsi untuk memperbarui nilai register setiap 2 detik
async def update_register_values():
    if infoMsg == True: print("4D|Start Loop")
    while True:
        new_values = gatherValues()
        if new_values is not None:
            store.setValues(3, 0, new_values)  # 3 = Holding Register
            log.debug(f"register values updated: {new_values}")
        else:
            print("4D|Waiting for reading data")
            log.warning("No data available to update register values.")

        print("4T|%s" % datetime.datetime.now())
        # print("4D|Still Running")
        sys.stdout.flush()
        await asyncio.sleep(2)

# Identifikasi perangkat
identity = ModbusDeviceIdentification()
identity.VendorName = 'CustomModbusServer'
identity.ProductCode = 'PYSERVER'
identity.ModelName = 'Modbus TCP Server'
identity.MajorMinorRevision = '1.0'

# Fungsi untuk menangani sinyal sistem dan menutup server dengan benar
def handle_exit(*args):
    log.info("Shutting down server...")
    exit(0)

# Tangkap sinyal sistem
signal.signal(signal.SIGINT, handle_exit)
signal.signal(signal.SIGTERM, handle_exit)

# Fungsi untuk menjalankan server
async def run_server():
    # Jalankan fungsi pembaruan data dan server secara bersamaan
    await asyncio.gather(
        update_register_values(),
        StartAsyncTcpServer(context, identity=identity, address=("0.0.0.0", 1502), allow_reuse_address=True)
    )
    
# Menjalankan server
asyncio.run(run_server())
