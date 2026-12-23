#!/usr/bin/env python3
from pymodbus.client import ModbusSerialClient
from time import sleep

client = ModbusSerialClient(method='rtu', port='/dev/ttyACM0', baudrate=9600)
dmcr_id = 13
adam_id = 14
loop = False

while True:
    getDMCR = client.read_holding_registers(0x1301, 4, slave = dmcr_id)
    try:
        DMCRval = getDMCR.registers
    except:
        print("Failed to read DMCR values, using default values")
        DMCRval = [0, 0, 0, 4]

    getADAM = client.read_coils(0, 16, slave = adam_id)
    try:
        ADAMval = getADAM.bits
    except:
        print("Failed to read ADAM coils, using default values")
        ADAMval = [False] * 16

    print(f"DMCR Values      = {DMCRval}")
    print(f"ADAM Coils       = {ADAMval}")
    print("~~~")
    sleep(1)