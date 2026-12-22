import datetime, sys, time, serial, math
from gurux_dlms import GXDLMSClient, GXReplyData, GXByteBuffer
from gurux_dlms.objects import GXDLMSRegister

debugMsg = False
infoMsg = True

def main():
    if infoMsg == True: print("5D|Starting DLMS Meter Reader")
    ser = serial.Serial("/dev/ttyUSB0", 9600, timeout=3)

    client = GXDLMSClient(True)
    client.client_address = 16
    client.server_address = 1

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
                    raise TimeoutError("Meter no response")
                buffer.set(data)

                if client.get_data(buffer, reply):
                    if reply.error:
                        raise RuntimeError(f"DLMS error: {reply.error}")
                    break
        return reply

    def read(obj, attribute):
        reply = request(client.read(obj, attribute))
        return client.update_value(obj, attribute, reply.value)

    def read_all_data(datalen=56):
        outputData = [0]*datalen
        try:
            outputData[0] = read(GXDLMSRegister("1.0.32.7.0.255"), 3) # L1 Voltage
            outputData[1] = read(GXDLMSRegister("1.0.52.7.0.255"), 3) # L2 Voltage
            outputData[2] = read(GXDLMSRegister("1.0.72.7.0.255"), 3) # L3 Voltage
            # outputData[3] = read(GXDLMSRegister("1.0.134.7.0.255"), 3) # L1-L2 Voltage
            # outputData[4] = read(GXDLMSRegister("1.0.135.7.0.255"), 3) # L2-L3 Voltage
            # outputData[5] = read(GXDLMSRegister("1.0.136.7.0.255"), 3) # L1-L3 Voltage
            outputData[3] = math.sqrt(outputData[0]**2 + outputData[1]**2 + outputData[0]*outputData[1])
            outputData[4] = math.sqrt(outputData[1]**2 + outputData[2]**2 + outputData[1]*outputData[2])
            outputData[5] = math.sqrt(outputData[0]**2 + outputData[2]**2 + outputData[0]*outputData[2])
            outputData[6] = read(GXDLMSRegister("1.0.31.7.0.255"), 3) # L1 Current
            outputData[7] = read(GXDLMSRegister("1.0.51.7.0.255"), 3) # L2 Current
            outputData[8] = read(GXDLMSRegister("1.0.71.7.0.255"), 3) # L3 Current
            outputData[9] = sum(outputData[6:9]) # Total Current
            outputData[10] = read(GXDLMSRegister("1.0.91.7.0.255"), 3) # Neutral Current
            outputData[17] = read(GXDLMSRegister("1.0.21.7.0.255"), 3) # L1 Active Power
            outputData[18] = read(GXDLMSRegister("1.0.41.7.0.255"), 3) # L2 Active Power
            outputData[19] = read(GXDLMSRegister("1.0.61.7.0.255"), 3) # L3 Active Power
            outputData[20] = read(GXDLMSRegister("1.0.1.7.0.255"), 3) # Total Active Power
            outputData[21] = read(GXDLMSRegister("1.0.23.7.0.255"), 3) # L1 Reactive Power
            outputData[22] = read(GXDLMSRegister("1.0.43.7.0.255"), 3) # L2 Reactive Power
            outputData[23] = read(GXDLMSRegister("1.0.63.7.0.255"), 3) # L3 Reactive Power
            outputData[24] = read(GXDLMSRegister("1.0.3.7.0.255"), 3) # Total Reactive Power
            outputData[25] = read(GXDLMSRegister("1.0.29.7.0.255"), 3) # L1 Apparent Power
            outputData[26] = read(GXDLMSRegister("1.0.49.7.0.255"), 3) # L2 Apparent Power
            outputData[27] = read(GXDLMSRegister("1.0.69.7.0.255"), 3) # L3 Apparent Power
            outputData[28] = read(GXDLMSRegister("1.0.9.7.0.255"), 3) # Total Apparent Power
            outputData[29] = read(GXDLMSRegister("1.0.33.7.0.255"), 3) # L1 Power Factor
            outputData[30] = read(GXDLMSRegister("1.0.53.7.0.255"), 3) # L2 Power Factor
            outputData[31] = read(GXDLMSRegister("1.0.73.7.0.255"), 3) # L3 Power Factor
            outputData[32] = read(GXDLMSRegister("1.0.13.7.0.255"), 3) # Average Power Factor
            outputData[33] = read(GXDLMSRegister("1.0.14.7.0.255"), 3) # Frequency
            outputData[34] = read(GXDLMSRegister("1.0.1.8.0.255"), 3) # Total Active Energy
            outputData[35] = read(GXDLMSRegister("1.0.3.8.0.255"), 3) # Total Reactive Energy
        except:
            pass
        return outputData

    if infoMsg == True: print("5D|Establishing DLMS connection...")
    try:
        # HDLC Handshake
        reply = request(client.snrm_request())
        client.parse_ua_response(reply.data)

        # DLMS Association
        reply = request(client.aarq_request())
        client.parse_aare_response(reply.data)
    except Exception as e:
        print(f"Failed to establish DLMS connection: {e}")
        if debugMsg == True: print("5D|Failed to establish DLMS connection")
        ser.close()
        return

    if infoMsg == True: print("Start Loop")
    # Read value
    try:
        while True:
            start_time = time.time()

            try:
                data = read_all_data(56)
                if debugMsg == True: print("5D|Data: %s" % data)
            except (TimeoutError, serial.SerialException) as e:
                data = [None] * 56
                print("5D|Failed to read data from DLMS meter:", e)

            # for name, obj in zip(names.values(), registers):
            #     if obj.value is not None:
            #         print(f"{name:<30} : {obj.value:.2f}")
            #     else:
            #         print(f"{name:<30} : {'Failed'}")

            cycleTime = (round(10000 * (time.time() - start_time)))/10000
            if debugMsg == True: print("5D|Cycle time %s" % cycleTime)
            print("5T|%s" % datetime.datetime.now())
            sys.stdout.flush()
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"Error occurred: {e}")
        if debugMsg == True: print("5D|Error occurred: %s" % e)
    finally:
        try:
            request(client.disconnect_request())
        except Exception as e:
            pass
        ser.close()

if __name__ == "__main__":
    main()
