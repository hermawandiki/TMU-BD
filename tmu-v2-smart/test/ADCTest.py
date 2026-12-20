import Adafruit_ADS1x15
from time import sleep
adc = Adafruit_ADS1x15.ADS1115(address = 0x48, busnum = 1)

while True:
    AnalogIn3 = adc.read_adc(3, gain = 2)
    AnalogIn2 = adc.read_adc(2, gain = 2)
    AnalogIn1 = adc.read_adc(1, gain = 2)
    AnalogIn0 = adc.read_adc(0, gain = 2)
    print("AnalogIn3 : ", AnalogIn3)
    print("AnalogIn2 : ", AnalogIn2)
    print("AnalogIn1 : ", AnalogIn1)
    print("AnalogIn0 : ", AnalogIn0)
    print("~~~")
    sleep(1)