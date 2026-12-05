#!/usr/bin/env python3
from pymodbus.client import ModbusSerialClient
import time

#init modbus device
client = ModbusSerialClient(method='rtu', port='/dev/ttyUSB0', baudrate=9600)
joni = False

def testBatch():
    getTemp = client.read_holding_registers(0, 3, slave = 7)
    getElect = client.read_holding_registers(0, 29, slave = 2)
    
    getPLC = client.read_holding_registers(55, 4, slave = 1)
    getOil = client.read_holding_registers(54, 1, slave = 1)
    
    #writePLC = clien, slave = 1)
    #writePLC = client.write_register(502, 0, slave = 1)
    #writeRly = client.write_coil(0, False, slave = 3)
    fragment_1 = getattr(getTemp, "registers", []) or [0]*3
    print(fragment_1)
    print(getElect.registers)
    print(getPLC.registers)
    print(getOil.registers)
    #print(writePLC)
    #print(writeRly)
    print("~~~")

#Loop
if joni:
    while True:
        testBatch()
        time.sleep(2)
        
else:   
    testBatch()
