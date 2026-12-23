import Adafruit_ADS1x15
from time import sleep
adc = Adafruit_ADS1x15.ADS1115(address = 0x48, busnum = 1)

while True:
    for ch in range(4):
        value = adc.read_adc(ch, gain = 1)
        print("Channel {} - Gain 1: {}".format(ch, value))
    for ch in range(4):
        value = adc.read_adc(ch, gain = 2)
        print("Channel {} - Gain 2: {}".format(ch, value))
    print("~~~")
    sleep(1)