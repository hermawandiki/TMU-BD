import tkinter as tk
from threading import Timer, Lock
import json
import math
import random
import struct

class parameter:
    def __init__(self, name, value, isWatched, highAlarm, lowAlarm, highTrip, lowTrip, status, trafoStat):
        self.name = name
        self.value = value
        self.isWatched = isWatched
        self.highAlarm = highAlarm
        self.lowAlarm = lowAlarm
        self.highTrip = highTrip
        self.lowTrip = lowTrip
        self.status = status
        self.trafoStat = trafoStat
        
    def toJson(self):
        return json.dumps(
            self,
            default=lambda o: o.__dict__, 
            sort_keys=True,
            indent=4)
    
def find_tap(input_value, input_output_map):
    sorted_data = sorted(input_output_map.items(), reverse=True, key=lambda x: x[1])
    for output, max_input in sorted_data:
        if input_value >= max_input:
            return output
    return 0 

def initParameter(dataSet, inputData, trafoSetting, trafoData, tripSetting, dataLen):
    paramThreshold = [[None]*dataLen, [None]*dataLen, [None]*dataLen, [None]*dataLen]
    paramTrip = [None]*dataLen
    arrayString = ["Voltage UN", "Voltage VN", "Voltage WN", 
                    "Voltage UV", "Voltage VW", "Voltage UW",
                    "Current U", "Current V", "Current W", 
                    "Total Current", "Neutral Current",
                    "THDV U", "THDV V", "THDV W",
                    "THDI U", "THDI V", "THDI W",
                    "Active Power U", "Active Power V", 
                    "Active Power W", "Total Active Power",
                    "Reactive Power U", "Reactive Power V", 
                    "Reactive Power W", "Total Reactive Power",
                    "Apparent Power U", "Apparent Power V", 
                    "Apparent Power W", "Total Apparent Power",
                    "Power Factor U", "Power Factor V", "Power Factor W",
                    "Average Power Factor", "Frequency",
                    "Active Energy", "Reactive Energy",
                    "Busbar Temperature U", "Busbar Temperature V", 
                    "Busbar Temperature W", "Top Oil Temperature",
                    "Winding Temperature U", "Winding Temperature V", 
                    "Winding Temperature W",  "Tank Pressure", "Oil Level",
                    "KRated U", "Derating U", 
                    "KRated V", "Derating V", 
                    "KRated W", "Derating W",
                    "H2 ppm", "Water Content ppm",
                    "Gap Voltage U-V", "Gap Voltage V-W", "Gap Voltage U-W"]
    iswatchBool = [False, False, False, True, True, True,
                    True, True, True, False, True, 
                    True, True, True, True, True, True,
                    False, False, False, False,
                    False, False, False, False,
                    False, False, False, False,
                    False, False, False, True, True, False, False,
                    True, True, True, True, True, True, True, True, True,
                    False, False, False, False, False, False, 
                    True, True, True, True, True]
    
    trafoSetting = list(trafoSetting)
    trafoSetting.pop(23)
    trafoSetting.pop(23)
    
    for i in range(0, 3):
        paramThreshold[0][i+3] = trafoSetting[2] #low trip Voltage
        paramThreshold[1][i+3] = trafoSetting[4] #low alarm Voltage
        paramThreshold[2][i+3] = trafoSetting[8] #high alarm Voltage
        paramThreshold[3][i+3] = trafoSetting[6] #high trip Voltage
        paramThreshold[2][i+53] = (trafoSetting[9] * trafoData[4])/(100 * math.sqrt(3)) #high alarm gap Voltage
        paramThreshold[3][i+53] = (trafoSetting[10] * trafoData[4])/(100 * math.sqrt(3)) #high trip gap Voltage
        paramThreshold[2][i+6] = (trafoSetting[21] * trafoData[6])/100 #high alarm Current Profile
        paramThreshold[3][i+6] = (trafoSetting[22] * trafoData[6])/100 #high trip Current Profile
        paramThreshold[2][i+40] = trafoSetting[17] #high alarm WTI Temp
        paramThreshold[3][i+40] = trafoSetting[18] #high trip WTI Temp
        paramThreshold[2][i+36] = trafoSetting[25] #high alarm Busbar Temp
        
        paramThreshold[3][i+36] = trafoSetting[26] #high trip Busbar Temp
        paramThreshold[2][i + 11] = trafoSetting[29] #high alarm THD Voltage Alarm
        paramThreshold[3][i + 11] = trafoSetting[30] #high trip THD Voltage Trip
        paramThreshold[2][i + 14] = trafoSetting[27] #high alarm THD Current Alarm
        paramThreshold[3][i + 14] = trafoSetting[28] #high trip THD Current Trip

        paramTrip[i+3] = tripSetting[1] #trip setting Voltage
        paramTrip[i+53] = tripSetting[2] #trip setting gap Voltage
        paramTrip[i+6] = tripSetting[7] #trip setting Current Profile
        paramTrip[i+40] = tripSetting[10] #trip setting WTI
        paramTrip[i+36] = tripSetting[5] #trip setting Busbar Temp
        paramTrip[i+11] = tripSetting[12] #trip setting THD Voltage
        paramTrip[i+14] = tripSetting[11] #trip setting THD Current

    paramThreshold[0][33] = trafoData[7] - ((trafoSetting[11] * trafoData[7])/100) #low trip Frequency
    paramThreshold[1][33] = trafoData[7] - ((trafoSetting[12] * trafoData[7])/100) #low alarm Frequency
    paramThreshold[2][33] = trafoData[7] + ((trafoSetting[14] * trafoData[7])/100) #high alarm Frequency
    paramThreshold[3][33] = trafoData[7] + ((trafoSetting[13] * trafoData[7])/100) #high trip Frequency
    paramThreshold[2][39] = trafoSetting[15] #high alarm Top Oil Temp
    paramThreshold[3][39] = trafoSetting[16] #high trip Top Oil Temp
    paramThreshold[1][32] = trafoSetting[19] #low alarm PF
    paramThreshold[0][32] = trafoSetting[20] #low trip PF
    paramThreshold[2][43] = trafoSetting[24] #high alarm Pressure Tank
    paramThreshold[3][43] = trafoSetting[23] #high trip Pressure Tank
    paramThreshold[2][10] = trafoSetting[31] #high alarm Neutral Current
    paramThreshold[3][10] = trafoSetting[32] #high trip Neutral Current
    paramThreshold[1][44] = 2 #low alarm Oil Level
    paramThreshold[0][44] = 1 #low trip Oil Level
    paramThreshold[2][51] = trafoSetting[33] #high alarm H2 ppm
    paramThreshold[3][51] = trafoSetting[34] #high trip H2 ppm
    paramThreshold[2][52] = trafoSetting[35] #high alarm Water Content ppm
    paramThreshold[3][52] = trafoSetting[36] #high trip Water Content ppm

    paramTrip[33] = tripSetting[3] #trip setting Frequency
    paramTrip[39] = tripSetting[4] #trip setting Oil Temp
    paramTrip[32] = tripSetting[6] #trip setting PF
    paramTrip[43] = tripSetting[8] #trip setting Tank Pressure
    paramTrip[10] = tripSetting[13] #trip setting Neutral Current
    paramTrip[44] = tripSetting[9] #trip setting Oil Level
    paramTrip[51] = tripSetting[14] #trip setting H2 ppm
    paramTrip[52] = tripSetting[15] #trip setting Water Content ppm

    for i in range(0, dataLen):            
        dataSet[i].name = arrayString[i]
        dataSet[i].value = inputData[i]
        dataSet[i].isWatched = iswatchBool[i]
        if dataSet[i].isWatched:
            dataSet[i].highAlarm = paramThreshold[2][i]
            dataSet[i].lowAlarm = paramThreshold[1][i]
            dataSet[i].highTrip = paramThreshold[3][i]
            dataSet[i].lowTrip = paramThreshold[0][i]
            if dataSet[i].highAlarm and dataSet[i].lowAlarm:
                if dataSet[i].value <= dataSet[i].lowTrip:
                    dataSet[i].status = 1
                    if paramTrip[i] == 0:
                        dataSet[i].trafoStat = 1
                    elif paramTrip[i] == 1:
                        dataSet[i].trafoStat = 2
                    elif paramTrip[i] == 2:
                        dataSet[i].trafoStat = 3
                elif dataSet[i].value > dataSet[i].lowTrip and dataSet[i].value <= dataSet[i].lowAlarm:
                    dataSet[i].status = 2
                    dataSet[i].trafoStat = 1
                elif dataSet[i].value > dataSet[i].lowAlarm and dataSet[i].value < dataSet[i].highAlarm:
                    dataSet[i].status = 3
                    dataSet[i].trafoStat = 0
                elif dataSet[i].value >= dataSet[i].highAlarm and dataSet[i].value < dataSet[i].highTrip:
                    dataSet[i].status = 4
                    dataSet[i].trafoStat = 1
                elif dataSet[i].value >= dataSet[i].highTrip:
                    dataSet[i].status = 5
                    if paramTrip[i] == 0:
                        dataSet[i].trafoStat = 1
                    elif paramTrip[i] == 1:
                        dataSet[i].trafoStat = 2
                    elif paramTrip[i] == 2:
                        dataSet[i].trafoStat = 3
            elif dataSet[i].highAlarm:
                if dataSet[i].value < dataSet[i].highAlarm:
                    dataSet[i].status = 3
                    dataSet[i].trafoStat = 0
                elif dataSet[i].value >= dataSet[i].highAlarm and dataSet[i].value < dataSet[i].highTrip:
                    dataSet[i].status = 4
                    dataSet[i].trafoStat = 1
                elif dataSet[i].value >= dataSet[i].highTrip:
                    dataSet[i].status = 5
                    if paramTrip[i] == 0:
                        dataSet[i].trafoStat = 1
                    elif paramTrip[i] == 1:
                        dataSet[i].trafoStat = 2
                    elif paramTrip[i] == 2:
                        dataSet[i].trafoStat = 3
            elif dataSet[i].lowAlarm:
                if dataSet[i].value <= dataSet[i].lowTrip:
                    dataSet[i].status = 1
                    if paramTrip[i] == 0:
                        dataSet[i].trafoStat = 1
                    elif paramTrip[i] == 1:
                        dataSet[i].trafoStat = 2
                    elif paramTrip[i] == 2:
                        dataSet[i].trafoStat = 3
                elif dataSet[i].value > dataSet[i].lowTrip and dataSet[i].value <= dataSet[i].lowAlarm:
                    dataSet[i].status = 2
                    dataSet[i].trafoStat = 1
                elif dataSet[i].value > dataSet[i].lowAlarm:
                    dataSet[i].status = 3
                    dataSet[i].trafoStat = 0
    return(dataSet)

def dataParser(exhibitStat, getTemp, getElect1, getElect2, getElect3, getH2, getMoist, dataLen, CTratio, PTratio):
    outputData = [0]*dataLen
    #parse getTemp
    try:
        outputData[36:39] = [(0 if member > 2400 else member/10) for member in getTemp.registers] #Busbar Temp
    except:
        pass
    #parse getElect1
    try:
        for i in range(0, 3):
            outputData[i] = (PTratio * getElect1.registers[i])/100 #Voltage Phase Neutral
            outputData[i + 3] = (PTratio * getElect1.registers[i+3])/100 #Voltage Phase Phase
            outputData[i + 6] = (CTratio * getElect1.registers[i+6])/1000 #Current
            outputData[i + 29] = (signedInt16Handler(getElect1.registers[i+21]))/1000 #PF
            outputData[i + 17] = (CTratio * PTratio * signedInt16Handler(getElect1.registers[i+15]))/10 #P
            outputData[i + 21] = (CTratio * PTratio * signedInt16Handler(getElect1.registers[i+18]))/10 #Q
        outputData[10] = (CTratio * getElect1.registers[9])/1000 #Neutral Current
        outputData[20] = (CTratio * PTratio * (signedInt32Handler(getElect1.registers[10:12]))[0])/10 #Psig
        outputData[24] = (CTratio * PTratio * (signedInt32Handler(getElect1.registers[12:14]))[0])/10 #Qsig
        outputData[33] = (getElect1.registers[24])/100 #Frequency 
        outputData[34] = (unsignedInt32Handler(getElect1.registers[25:27]))/10 #kWh
        outputData[35] = (unsignedInt32Handler(getElect1.registers[27:]))/10 #kVARh
        outputData[32] = (outputData[29] + outputData[30] + outputData[31])/3 #Average PF
        outputData[9] = (outputData[6] + outputData[7] + outputData[8])/3 #Average Current
        outputData[53] = abs(outputData[0] - outputData[1]) #Gap Voltage Un-Vn
        outputData[54] = abs(outputData[1] - outputData[2]) #Gap Voltage Vn-Wn
        outputData[55] = abs(outputData[0] - outputData[2]) #Gap Voltage Un-Wn
    except:
        pass
    #parse getElect2
    try:
        for i in range(0, 3):
            outputData[i + 25] = (CTratio * PTratio * (getElect2.registers[i])/10) #S
        outputData[28] = (CTratio * PTratio * (unsignedInt32Handler(getElect2.registers[3:]))/10) #Ssig
    except:
        pass
    #parse getElect3
    try:
        for i in range(0, 3):
            outputData[i + 11] = (getElect3.registers[i])/10 #THD Voltage
            outputData[i + 14] = (getElect3.registers[i+3])/10 #THD Current
    except:
        pass
    #parse getH2 and getMoist
    try:
        outputData[51] = getH2.registers[0] #H2 ppm
        outputData[52] = getMoist.registers[2] #Water Content ppm
        outputData[39] = (getMoist.registers[0])/10 #Top Oil Temp.
    except:
        pass
    
    #Exhibition only
    if exhibitStat:
        outputData = randomify(dataLen)

    return outputData

def dataParserPM2100(exhibitStat, getTemp, getVoltage, getCurrent, getPower, getFreq, getWh, getVARh, getTHDi, getTHDv, dataLen, CTratio, PTratio):
    outputData = [0]*dataLen
    #parse getTemp
    try:
        outputData[36:39] = [(0 if member > 2400 else member/10) for member in getTemp.registers] #Busbar Temp
    except:
        pass
    #parse getVoltage, getCurrent, getPower, getFreq, getWh, getVARh, getTHDi, getTHDv
    try:
        for i in range(0, 3):
            outputData[i] = float32Handler(getVoltage.registers[(i*2)+8:(i*2)+10]) #Voltage Phase Neutral
            outputData[i + 3] = float32Handler(getVoltage.registers[i*2:(i*2)+2]) #Voltage Phase Phase
            outputData[i + 6] = float32Handler(getCurrent.registers[i*2:(i*2)+2]) #Current
            outputData[i + 11] = float32Handler(getTHDv.registers[i*2:(i*2)+2]) #THD Voltage
            outputData[i + 14] = float32Handler(getTHDi.registers[i*2:(i*2)+2]) #THD Current
            outputData[i + 17] = float32Handler(getPower.registers[(i*2):(i*2)+2]) #Active Power (P)
            outputData[i + 21] = float32Handler(getPower.registers[(i*2)+8:(i*2)+10]) #Reactive Power (Q)
            outputData[i + 25] = float32Handler(getPower.registers[(i*2)+16:(i*2)+18]) #Apparent Power (S)
            outputData[i + 29] = float4QHandler(getPower.registers[(i*2)+24:(i*2)+26]) #Power Factor (PF)
        outputData[9] = (outputData[6] + outputData[7] + outputData[8])/3 #Average Current
        outputData[10] = float32Handler(getCurrent.registers[6:8]) #Neutral Current
        outputData[20] = float32Handler(getPower.registers[6:8]) #Total Active Power (Psig)
        outputData[24] = float32Handler(getPower.registers[14:16]) #Total Reactive Power (Qsig)
        outputData[28] = float32Handler(getPower.registers[22:24]) #Total Apparent Power (Ssig)
        outputData[32] = (outputData[29] + outputData[30] + outputData[31])/3 #Average PF
        outputData[33] = float32Handler(getFreq.registers[0:2]) #Frequency
        outputData[34] = int64Handler(getWh.registers[0:5]) #kWh
        outputData[35] = int64Handler(getVARh.registers[0:5]) #kVARh
        outputData[53] = abs(outputData[0] - outputData[1]) #Gap Voltage Un-Vn
        outputData[54] = abs(outputData[1] - outputData[2]) #Gap Voltage Vn-Wn
        outputData[55] = abs(outputData[0] - outputData[2]) #Gap Voltage Un-Wn
    except:
        pass
    #parse getH2 and getMoist
    try:
        outputData[51] = 0
        outputData[52] = 0
        outputData[39] = 0
    except:
        pass
    #Exhibition only
    if exhibitStat:
        outputData = randomify(dataLen)

    return outputData

def randomify(dataLen):
    outputData = [0]*dataLen
    #randomify getTemp
    try:
        outputData[36] = (random.randint(3500, 4200))/100
        outputData[37] = (random.randint(3500, 4200))/100
        outputData[38] = (random.randint(3500, 4200))/100 #busbar Temp
    except:
        pass
    #randomify getElect1
    try:
        for i in range(0, 3):
            outputData[i] = (random.randint(21750, 23050))/100 #Voltage Phase Neutral
            outputData[i + 3] = math.pow(3, 0.5) * outputData[i] #Voltage Phase Phase
            outputData[i + 6] = (random.randint(400000, 750000))/1000 #Current
            outputData[i + 29] = (random.randint(900, 1000))/1000 #PF
            outputData[i + 17] = outputData[i + 3] * outputData[i + 6] * outputData[i + 29] #P
            outputData[i + 21] = outputData[i + 3] * outputData[i + 6] * math.sin(math.acos(outputData[i + 29])) #Q
        #outputData[10] = math.sqrt(math.pow(outputData[6], 2) + math.pow(outputData[7], 2) + math.pow(outputData[8], 2) - outputData[6]*outputData[7] - outputData[7]*outputData[8] - outputData[6]*outputData[8]) #Neutral Current
        outputData[10] = (random.randint(4920, 10000))/1000
        outputData[20] = outputData[17] + outputData[18] + outputData[19] #Psig
        outputData[24] = outputData[21] + outputData[22] + outputData[23]  #Qsig
        outputData[33] = (random.randint(4920, 5000))/100 #Frequency 
        outputData[34] = 43516251 #kWh
        outputData[35] = 3562 #kVARh
        outputData[32] = (outputData[29] + outputData[30] + outputData[31])/3 #Average PF
        outputData[9] = outputData[6] + outputData[7] + outputData[8] #Total Current
        outputData[53] = abs(outputData[0] - outputData[1]) #Gap Voltage Un-Vn
        outputData[54] = abs(outputData[1] - outputData[2]) #Gap Voltage Vn-Wn
        outputData[55] = abs(outputData[0] - outputData[2]) #Gap Voltage Un-Wn
    except:
        pass
    #parse getElect2
    try:
        for i in range(0, 3):
            outputData[i + 25] = outputData[i + 6] * outputData[i + 3] #S
        outputData[28] = outputData[25] + outputData[26] + outputData[27] #Ssig
    except:
        pass
    #parse getElect3
    try:
        for i in range(0, 3):
            outputData[i + 11] = (random.randint(12, 40))/10 #THD Voltage
            outputData[i + 14] = (random.randint(10, 100))/10 #THD Current
    except:
        pass
    #parse getH2 and getMoist
    try:
        outputData[51] = random.randint(0, 9) #H2 ppm
        outputData[52] = random.randint(0, 9) #Water Content ppm
    except:
        pass
    return outputData

def harmonicParser(inputArg):
    try:
        inputList = [inputArg.registers[0:30], inputArg.registers[30:60], inputArg.registers[60:]]
        outputList = [[0]*15, [0]*15, [0]*15]
        harmIndex = 0
        for i in range(0, 3):
            for j in range(0, len(outputList[i])):
                if j % 2 == 1:
                    outputList[i][harmIndex] = (inputList[i][j])/10
                    harmIndex = harmIndex + 1
            harmIndex = 0
            outputList[i].insert(0, 100)
    except:
        outputList = [[0]*16, [0]*16, [0]*16]
    return outputList

def harmonicParserPM2100(getHarmA, getHarmB, getHarmC):
    try: 
        inputList = [getHarmA, getHarmB, getHarmC]
        outputList = [[], [], []]
        for i in range(0, 3):
            registers = inputList[i].registers
            for j in range(15):
                index = j * 6
                value = float32Handler(registers[index:index + 2])
                if math.isnan(value):
                    value = 0.0
                outputList[i].append(value)
    except:
        outputList = [[0]*16, [0]*16, [0]*16]
    return outputList

def efficiencyParser(inputArg):
    try:
        cosPhi = 1.0
        capacity, ratedCurrentLowVoltage, noLoadLoss, fullLoadLoss, Iavg = inputArg

        # loadLoss = Iavg / ratedCurrentLowVoltage / fullLoadLoss
        loadLoss = fullLoadLoss * (Iavg / ratedCurrentLowVoltage) ** 2
        result = (1 - (noLoadLoss + loadLoss) / (capacity * cosPhi * 1000 + noLoadLoss + loadLoss)) * 100
        
        return math.floor(result * 100)/100
    except:
        return 0

def signedInt16Handler(data):
    if data > (math.pow(2, 16))/2:
        data = data - math.pow(2, 16)
    else:
        data = data
    return data

def signedInt32Handler(dataset):
    hexData = [hex(member)[2:] for member in dataset]
    idata = [0]*int(len(dataset)/2)
    for i in range(0, len(hexData)): 
        while len(hexData[i]) < 4: hexData[i] = "0" + hexData[i]
    for i in range(0, int(len(hexData)/2)):
        tempData = int((hexData[i*2+1] + hexData[i*2]),16)
        if tempData > (math.pow(2, 32))/2:
            idata[i] = tempData - math.pow(2, 32)
        else:
            idata[i] = tempData
    return idata

def unsignedInt32Handler(dataset):
    hexData = [hex(member)[2:] for member in dataset]
    for i in range(0, len(hexData)): 
        while len(hexData[i]) < 4: hexData[i] = "0" + hexData[i]
    tempData = int((hexData[1] + hexData[0]),16)
    return tempData

def float32Handler(registers):
    if len(registers) != 2:
        raise ValueError("FLOAT32 butuh 2 register cak...")
    raw = (registers[0] << 16) | registers[1]
    return struct.unpack(">f", raw.to_bytes(4, byteorder="big"))[0]

def int64Handler(registers):
    if len(registers) != 4:
        raise ValueError("INT64 butuh 4 register cak...")
    raw = 0
    for register in registers:
        raw = (raw << 16) | register
    if raw & (1 << 63):
        raw -= 1 << 64
    return raw

def float4QHandler(registers):
    reg_val = float32Handler(registers)
    if reg_val > 1:
        pf_val = 2 - reg_val
        status = "leading"
    elif reg_val < -1:
        pf_val = -2 - reg_val
        status = "leading"
    elif abs(reg_val) == 1:
        pf_val = reg_val
        status = "unity"
    else:
        pf_val = reg_val
        status = "lagging"
    return pf_val

def binaryToDecimal(binaryList):
    decimal = 0
    i = 0
    for bit in binaryList:
        decimal = decimal + bit * math.pow(2, i)
        i += 1
    return int(decimal)

def convertBinList(stateDI, stateDO, tripStatus):
    binList = [0, 0, 0, 0, 0]

    binDI = [0]*6
    for i in range(0, 6):
        binDI[i] = stateDI[i][2]
    binList[0] = binaryToDecimal(binDI)

    binDO = [0]*5
    for i in range(0, 5):
        binDO[i] = stateDO[i][2]
    binList[1] = binaryToDecimal(binDO)

    binAlarm = [0]*len(tripStatus)
    binTrip1 = [0]*len(tripStatus)
    binTrip2 = [0]*len(tripStatus)
    for i in range(0, len(tripStatus)):
        if tripStatus[i] == 0:
            binAlarm[i] = 0
            binTrip1[i] = 0
            binTrip2[i] = 0
        elif tripStatus[i] == 1:
            binAlarm[i] = 1
            binTrip1[i] = 0
            binTrip2[i] = 0
        elif tripStatus[i] == 2:
            binAlarm[i] = 0
            binTrip1[i] = 1
            binTrip2[i] = 0
        elif tripStatus[i] == 3:
            binAlarm[i] = 0
            binTrip1[i] = 0
            binTrip2[i] = 1
        else:
            pass
    binList[2] = binaryToDecimal(binAlarm)
    binList[3] = binaryToDecimal(binTrip1)
    binList[4] = binaryToDecimal(binTrip2)

    return binList 

class sqlLibrary():
    sqlTrafoSetting = "SELECT * FROM transformer_settings"
    sqlTrafoData = "SELECT * FROM transformer_data"
    sqlTrafoStatus = "SELECT * FROM transformer_status"
    sqlTripStatus = "SELECT * FROM trip_status"
    sqlTripSetting = "SELECT * FROM trip_settings"
    sqlDIscan = "SELECT * FROM di_scan"
    sqlDOscan = "SELECT * FROM do_scan"
    sqlConstantWTI = "SELECT WindingExponent, K21, K22, T0, Tw FROM constanta_value WHERE typeCooling = %s"
    sqlFailure = "SELECT * FROM failure_log"
    sqlLastFailure = "SELECT * FROM failure_log ORDER BY failure_id DESC LIMIT 1"
    sqlResolveFailure = "UPDATE failure_log SET duration = %s WHERE failure_id = %s"
    sqlUpdateTrafoStat = "UPDATE transformer_data SET status = %s WHERE trafoId = 1"
    sqlUpdateTapPos = "UPDATE transformer_data SET impedance = %s WHERE trafoId = 1"
    sqlUpdateTransformerStatus = """UPDATE transformer_status SET 
                    Vab = %s , Vbc = %s , Vca = %s ,
                    Current1 = %s , Current2 = %s , Current3 = %s , Ineutral = %s ,
                    THDVoltage1 = %s, THDVoltage2 = %s , THDVoltage3 = %s , 
                    THDCurrent1 = %s, THDCurrent2 = %s , THDCurrent3 = %s ,                
                    PF = %s , Freq = %s , BusTemp1 = %s , BusTemp2 = %s , BusTemp3 = %s ,
                    OilTemp = %s , WTITemp1 = %s , WTITemp2 = %s , WTITemp3 = %s ,
                    Pressure = %s , OilLevel = %s , H2ppm = %s , Moistureppm = %s ,
                    Uab = %s , Ubc = %s , Uca = %s WHERE trafoId = 1"""
    sqlUpdateTripStatus = """UPDATE trip_status SET 
                    Vab = %s , Vbc = %s , Vca = %s ,
                    Current1 = %s , Current2 = %s , Current3 = %s , Ineutral = %s ,
                    THDVoltage1 = %s, THDVoltage2 = %s , THDVoltage3 = %s , 
                    THDCurrent1 = %s, THDCurrent2 = %s , THDCurrent3 = %s ,                
                    PF = %s , Freq = %s , BusTemp1 = %s , BusTemp2 = %s , BusTemp3 = %s ,
                    OilTemp = %s , WTITemp1 = %s , WTITemp2 = %s , WTITemp3 = %s ,
                    Pressure = %s , OilLevel = %s , H2ppm = %s , Moistureppm = %s ,
                    Uab = %s , Ubc = %s , Uca = %s WHERE trafoId = 1"""
    sqlUpdateVHarm1 = """UPDATE voltage_harmonic SET 
                    1st = %s , 3rd = %s , 5th = %s , 7th = %s , 9th = %s , 11th = %s , 
                    13th = %s , 15th = %s , 17th = %s , 19th = %s , 21th = %s , 23th = %s , 
                    25th = %s , 27th = %s , 29th = %s , 31th = %s WHERE Phase = 1"""
    sqlUpdateVHarm2 = """UPDATE voltage_harmonic SET 
                    1st = %s , 3rd = %s , 5th = %s , 7th = %s , 9th = %s , 11th = %s , 
                    13th = %s , 15th = %s , 17th = %s , 19th = %s , 21th = %s , 23th = %s , 
                    25th = %s , 27th = %s , 29th = %s , 31th = %s WHERE Phase = 2"""
    sqlUpdateVHarm3 = """UPDATE voltage_harmonic SET 
                    1st = %s , 3rd = %s , 5th = %s , 7th = %s , 9th = %s , 11th = %s , 
                    13th = %s , 15th = %s , 17th = %s , 19th = %s , 21th = %s , 23th = %s , 
                    25th = %s , 27th = %s , 29th = %s , 31th = %s WHERE Phase = 3"""
    sqlUpdateIHarm1 = """UPDATE current_harmonic SET 
                    1st = %s , 3rd = %s , 5th = %s , 7th = %s , 9th = %s , 11th = %s , 
                    13th = %s , 15th = %s , 17th = %s , 19th = %s , 21th = %s , 23th = %s , 
                    25th = %s , 27th = %s , 29th = %s , 31th = %s WHERE Phase = 1"""
    sqlUpdateIHarm2 = """UPDATE current_harmonic SET 
                    1st = %s , 3rd = %s , 5th = %s , 7th = %s , 9th = %s , 11th = %s , 
                    13th = %s , 15th = %s , 17th = %s , 19th = %s , 21th = %s , 23th = %s , 
                    25th = %s , 27th = %s , 29th = %s , 31th = %s WHERE Phase = 2"""
    sqlUpdateIHarm3 = """UPDATE current_harmonic SET 
                    1st = %s , 3rd = %s , 5th = %s , 7th = %s , 9th = %s , 11th = %s , 
                    13th = %s , 15th = %s , 17th = %s , 19th = %s , 21th = %s , 23th = %s , 
                    25th = %s , 27th = %s , 29th = %s , 31th = %s WHERE Phase = 3"""
    sqlInsertData = """INSERT INTO reading_data (timestamp,
                    Van, Vbn, Vcn, Vab, Vbc, Vca, Ia, Ib, Ic, Iavg, Ineutral,
                    THDV1, THDV2, THDV3, THDI1, THDI2, THDI3,
                    Pa, Pb, Pc, Psig, Qa, Qb, Qc, Qsig, Sa, Sb, Sc, Ssig,
                    PFa, PFb, PFc, PFsig, Freq, kWh, kVARh, 
                    BusTemp1, BusTemp2, BusTemp3, OilTemp,
                    WTITemp1, WTITemp2, WTITemp3, Press, Level,
                    KRateda, deRatinga, KRatedb, deRatingb, KRatedc, deRatingc,
                    H2ppm, Moistureppm, UnbalanceUV, UnbalanceVW, UnbalanceUW) VALUES
                    (%s, %s, %s, %s, %s, %s, %s, %s, %s, 
                    %s, %s, %s, %s, %s, %s, %s, %s, 
                    %s, %s, %s, %s, %s, %s, %s, %s, 
                    %s, %s, %s, %s, %s, %s, %s, %s, 
                    %s, %s, %s, %s, %s, %s, %s, %s, 
                    %s, %s, %s, %s, %s, %s, %s, %s, 
                    %s, %s, %s, %s, %s, %s, %s, %s)"""
    sqlInsertFailure = "INSERT INTO failure_log (time_start, failure_type, parameter, parameterValue) VALUES (%s, %s, %s, %s)"


class TimerEx(object):
    """
    A reusable thread safe timer implementation
    """

    def __init__(self, interval_sec, function, *args, **kwargs):
        """
        Create a timer object which can be restarted

        :param interval_sec: The timer interval in seconds
        :param function: The user function timer should call once elapsed
        :param args: The user function arguments array (optional)
        :param kwargs: The user function named arguments (optional)
        """
        self._interval_sec = interval_sec
        self._function = function
        self._args = args
        self._kwargs = kwargs
        # Locking is needed since the '_timer' object might be replaced in a different thread
        self._timer_lock = Lock()
        self._timer = None

    def start(self, restart_if_alive=True):
        """
        Starts the timer and returns this object [e.g. my_timer = TimerEx(10, my_func).start()]

        :param restart_if_alive: 'True' to start a new timer if current one is still alive
        :return: This timer object (i.e. self)
        """
        with self._timer_lock:
            # Current timer still running
            if self._timer is not None:
                if not restart_if_alive:
                    # Keep the current timer
                    return self
                # Cancel the current timer
                self._timer.cancel()
            # Create new timer
            self._timer = Timer(self._interval_sec, self.__internal_call)
            self._timer.start()
        # Return this object to allow single line timer start
        return self

    def cancel(self):
        """
        Cancels the current timer if alive
        """
        with self._timer_lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None

    def is_alive(self):
        """
        :return: True if current timer is alive (i.e not elapsed yet)
        """
        with self._timer_lock:
            if self._timer is not None:
                return self._timer.is_alive()
        return False

    def __internal_call(self):
        # Release timer object
        with self._timer_lock:
            self._timer = None
        # Call the user defined function
        self._function(*self._args, **self._kwargs)

def initTkinter():
    class MyScreen:
        screen = tk.Tk()
        screen.title("TMU Gateway")
        width = screen.winfo_screenwidth()
        height = screen.winfo_screenheight()
        screen.geometry("%dx%d" % (width, height))
        screen.configure(background='#17C0EB')
        screen.attributes('-topmost', False)
        screen.withdraw()

        restartBtn = tk.Button(screen, text="Restart", font=("Helvetica", 16), height=1, width=7)

        # Proc1 - Data Handler
        stopBtn1 = tk.Button(screen, text="Stop", font=("Helvetica", 16), height=1, width=7)
        prog1Txt = tk.Label(screen, font=("Helvetica", 16), text="Data Handler Status")
        prog1Lbl = tk.Label(screen, font=("Helvetica", 16))
        lastHB1Txt = tk.Label(screen, font=("Helvetica", 16), text="Last Heartbeat")
        lastHB1Lbl = tk.Label(screen, font=("Helvetica", 16))
        debug1Txt = tk.Label(screen, font=("Helvetica", 16), text="Debug Message")
        debug1Lbl = tk.Label(screen, font=("Helvetica", 16))

        # Proc2 - Module IO
        stopBtn2 = tk.Button(screen, text="Stop", font=("Helvetica", 16), height=1, width=7)
        prog2Txt = tk.Label(screen, font=("Helvetica", 16), text="Module IO Status")
        prog2Lbl = tk.Label(screen, font=("Helvetica", 16))
        lastHB2Txt = tk.Label(screen, font=("Helvetica", 16), text="Last Heartbeat")
        lastHB2Lbl = tk.Label(screen, font=("Helvetica", 16))
        debug2Txt = tk.Label(screen, font=("Helvetica", 16), text="Debug Message")
        debug2Lbl = tk.Label(screen, font=("Helvetica", 16))

        # Proc3 - Display GUI
        stopBtn3 = tk.Button(screen, text="Stop", font=("Helvetica", 16), height=1, width=7)
        prog3Txt = tk.Label(screen, font=("Helvetica", 16), text="Display GUI Status")
        prog3Lbl = tk.Label(screen, font=("Helvetica", 16))
        lastHB3Txt = tk.Label(screen, font=("Helvetica", 16), text="Last Heartbeat")
        lastHB3Lbl = tk.Label(screen, font=("Helvetica", 16))
        debug3Txt = tk.Label(screen, font=("Helvetica", 16), text="Debug Message")
        debug3Lbl = tk.Label(screen, font=("Helvetica", 16))

        # Proc4 - Modbus TCP Server
        stopBtn4 = tk.Button(screen, text="Stop", font=("Helvetica", 16), height=1, width=7)
        prog4Txt = tk.Label(screen, font=("Helvetica", 16), text="Modbus TCP Status")
        prog4Lbl = tk.Label(screen, font=("Helvetica", 16))
        lastHB4Txt = tk.Label(screen, font=("Helvetica", 16), text="Last Heartbeat")
        lastHB4Lbl = tk.Label(screen, font=("Helvetica", 16))
        debug4Txt = tk.Label(screen, font=("Helvetica", 16), text="Debug Message")
        debug4Lbl = tk.Label(screen, font=("Helvetica", 16))

    mainScreen = MyScreen()

    # Text
    mainScreen.prog1Txt.place(x=10, y=50)
    mainScreen.lastHB1Txt.place(x=10, y=80)
    mainScreen.debug1Txt.place(x=10, y=110)

    mainScreen.prog2Txt.place(x=10, y=150)
    mainScreen.lastHB2Txt.place(x=10, y=180)
    mainScreen.debug2Txt.place(x=10, y=210)
    
    mainScreen.prog3Txt.place(x=10, y=250)
    mainScreen.lastHB3Txt.place(x=10, y=280)
    mainScreen.debug3Txt.place(x=10, y=310)
    
    mainScreen.prog4Txt.place(x=10, y=350)
    mainScreen.lastHB4Txt.place(x=10, y=380)
    mainScreen.debug4Txt.place(x=10, y=410)

    # Label
    mainScreen.prog1Lbl.place(x=225, y=50)
    mainScreen.lastHB1Lbl.place(x=225, y=80)
    mainScreen.debug1Lbl.place(x=225, y=110)

    mainScreen.prog2Lbl.place(x=225, y=150)
    mainScreen.lastHB2Lbl.place(x=225, y=180)
    mainScreen.debug2Lbl.place(x=225, y=210)

    mainScreen.prog3Lbl.place(x=225, y=250)
    mainScreen.lastHB3Lbl.place(x=225, y=280)
    mainScreen.debug3Lbl.place(x=225, y=310)

    mainScreen.prog4Lbl.place(x=225, y=350)
    mainScreen.lastHB4Lbl.place(x=225, y=380)
    mainScreen.debug4Lbl.place(x=225, y=410)

    # Button
    mainScreen.stopBtn1.place(x=325, y=40)
    mainScreen.stopBtn2.place(x=325, y=140)
    mainScreen.stopBtn3.place(x=325, y=240)
    mainScreen.stopBtn4.place(x=325, y=340)
    
    mainScreen.restartBtn.place(x=10, y=500)

    return mainScreen