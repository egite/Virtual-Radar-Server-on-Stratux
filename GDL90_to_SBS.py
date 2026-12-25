#!/usr/bin/env python

# Usage:    GDL90_to_SBS.py UDP_PORT TCP_PORT
# Example:  GDL90_to_SBS.py 4000 33333

# This Python program is intended to connect to Stratux's UDP port 4000 and translate the data into
# SBS format.  It makes those data available on a specified TCP port (e.g., 33333). 
# Two kinds of message are translated to SBS format:
#   - UAT basic and UAT long reports (978 MHz) from aircraft.
#   - Stratux's ownship report (ID 10): your own GPS position, once a second.  Keep this one.  Without it
#     VRS shows your aircraft only when a radio happens to hear it, which on the ground is almost never
#     (in one logged flight: no 978 reports of it on the ground, and in the air only the rebroadcasts
#     from FAA ground stations).
# While the ownship report is current, 978 reports of the same ICAO address are skipped.  They are those
# rebroadcasts, slightly late, and would make your icon jump back and forth.
#
# Stratux's traffic report (ID 20) is ignored: it mixes in 1090 targets, which VRS already gets from
# dump1090, and every 978 target in it also arrives as a basic or long report.  FIS-B uplinks are
# ignored too.
# Useful only for U.S.-based pilots.
#
# It is intended to allow Virtual Radar Server to run alongside Stratux and see all data including UAT,
# not just ADS-B.  On Stratux, ADS-B data are available via dump1090 on port 30003 but Stratux doesn't run
# dump978 to use uat2esnt with.
#
# With this program running, the UAT traffic visible to Stratux is available to VRS on a specified TCP
# port (e.g., 33333).  I suggest a "UAT" receiver on port 33333 (with BaseStation format), an "ADS-B"
# receiver on port 30003 and a "merged" feed with both those receivers.

# Installation of VRS on Stratux can be done by:
#   Enable developer mode on Stratux:
#     Click 8 times quickly on the version number on the main Stratux status webpage then reboot.
#   Ssh into stratux and follow the steps on https://www.virtualradarserver.co.uk/Mono.aspx 
#     Use the latest preview version of VRS:  https://github.com/vradarserver/vrs/releases
#     Place the installation in /home/pi/VRS/
#     Default login credentials for Stratux:  user: pi, password: raspberry
#     Add the following line to the crontab on Stratux (run 'crontab -e')
#       @reboot sleep 60 ; mono /home/pi/VRS/VirtualRadar.exe -nogui
#   Use E's VRS Database-Updater to create a complete database of all FAA and Canadian aircraft.
#     https://github.com/egite/E-s-VRS-Database-Updater/
#     Scp the AircraftOnlineLookupCache.sqb file created from E's updater program to stratux at:
#       /home/pi/.local/share/VirtualRadar/
#     Update this database by repeating the above twp steps when you think that aircraft registrations
#     are stale.  Every few months of perhaps appropriate.
#   Optional but highly recommended for VRS:  
#     Grab a complete set of silhouettes and operator flags.  There are several easily found sources.
#     You should run 'mogrify' on all silhouette bitmaps to be sure VRS can render them.  
#     In your silhouettes directory, with Stratux connected to the internet:
#       sudo apt-get update 
#       sudo apt-get install imagemagick
#       mogrify -format bmp -define bmp:format=bmp3 *.bmp
# Then place this Python program in /home/pi/ on Stratux.

# This Python program is not intended to make an installation of VRS on Stratux available for
# decisions related to aircraft operations.
#
# -E 2-Nov-2025, ownship restored 24-Dec-2026

# This Python program should be run on Stratux via the crontab as a script called every minute.
# After installing VRS and this Python program as explained above, place the script below
#  (between the scissors) into /home/pi/
# Remove the first hash symbol (#) from each line in the script below. 
# Run 'chmod 755 /home/pi/GDL90_to_SBS-check.sh' to ensure the script is executable.
# Add the following line to the crontab (run 'crontab -e'):
#   * * * * /home/pi/GDL90_to_SBS-check.sh
#
#---------8<---------------DON'T INCLUDE THIS LINE

#while true ; do   
#  pgrep -a python | grep GDL90_to_SBS.py | grep 4000 | grep 33333 >/dev/null 2>/dev/null
#  if [ $? != 0 ] ; then
#    #echo "`date "+%d-%b-%y %H:%M:%S"`:  GDL90_to_SBS for stratux not up" >> /home/pi/GDL90_to_SBS_failures.txt
#    #echo "GDL90_to_SBS.py for stratux not not up."
#    /home/pi/GDL90_to_SBS.py 4000 33333 >/dev/null 2>>/home/pi/GDL90_to_SBS_failures.txt
#    echo "GDL90_to_SBS.py for stratux ended prematurely with $errormsg at `date "+%d-%b-%y %H:%M:%S"`." >> /home/pi/GDL90_to_SBS_failures.txt
#    sleep 1
#  fi
#done

#---------->8--------------DON'T INCLUDE THIS LINE

CRC_Table=[]

Callsign_Array=["0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
"A", "B", "C", "D", "E", "F", "G", "H", "I", "J",
"K", "L", "M", "N", "O", "P", "Q", "R", "S", "T",
"U", "V", "W", "X", "Y", "Z", " ", " ", " ", " ",
" ", " ", " ", " "," ", " ", " ", " "," ", " ", " ", " "," ", " ", " ", " "," ", " ", " ", " "]

Emitter_Array=["cluster","light","medium","medium+","medium++","heavy","highly manoeuverable",
"rotocraft","reserved","glider/sailplane","light than air","parachutist/skydiver","ultralight/hang glider/paraglider",
"reserved","unmanned aerial vehicle","space/trans-atmospheric aircraft","reserved","emergency vehicle",
"service vehicle","point obstacle"]
#----------------------------
def CRCInit():
  global CRC_Table
  for i in range(0,256):
       CRC=(i*256)&65535
       for bitctr in range(0,8):
            if (CRC&32768)>0:
                 temp=4129
            else:
                 temp=0
            CRC=((CRC*2)&65535) ^ temp
            CRC=CRC&65535
       CRC_Table.append(CRC)
  return CRC_Table

#----------------------------
def CRCCompute(BlockData, BlockLength):
  CRCcalc=0
  if len(BlockData) == BlockLength:
       for i in range(0,BlockLength):
            temp0=CRCcalc // 256
            temp1=CRC_Table[temp0]
            temp2=(CRCcalc*256)&65535
            temp3=temp1 ^ temp2
            CRCcalc=temp3 ^ BlockData[i]
  else:
       CRCcalc = 999999999
  return CRCcalc

#----------------------------
def deframe(data):
    # Split a UDP datagram into GDL90 messages: drop the 0x7E flags, undo the 0x7D byte stuffing and
    # check the CRC.  Each message comes back with a 0x7E in front so the byte offsets below match the
    # framed layout in the GDL90 ICD (message ID at [1], UAT payload from [5]).
    msgs = []
    for chunk in data.split(b"\x7e"):
        body = bytearray()
        esc = False
        for b in chunk:
            if esc:
                body.append(b ^ 0x20)
                esc = False
            elif b == 0x7D:
                esc = True
            else:
                body.append(b)
        if len(body) < 3:
            continue
        if CRCCompute(body[:-2], len(body)-2) == body[-1]*256 + body[-2]:
            msgs.append(b"\x7e" + bytes(body[:-2]))
    return msgs

#----------------------------
def Ownship_Report(data):
    # GDL90 ownship report (ID 10): flag + ID + 27 bytes, laid out as in the GDL90 ICD, section 3.5.1.

    global SBS
    global Ownship_ICAO
    global Ownship_Time

    SBS = ""

    if len(data) < 29:
        return

    Latitude = int.from_bytes(data[6:9], "big", signed=True) * 180 / 8388608
    Longitude = int.from_bytes(data[9:12], "big", signed=True) * 180 / 8388608
    if Latitude == 0 and Longitude == 0:   # no position
        return

    # This is OwnshipModeS from Stratux's settings, or F00000 when that isn't set.
    ICAO = data[3:6].hex().upper()

    n = data[12]*16 + (data[13] >> 4)
    if n == 4095:
        Altitude = ""
    else:
        Altitude = n*25 - 1000

    # Stratux sets the airborne bit whenever it has a GPS ground track, so it is usually set on the
    # ground too.
    if data[13] & 8:
        squat = 0
        MID = 4
    else:
        squat = 1
        MID = 2

    Speed_H = data[15]*16 + (data[16] >> 4)
    if Speed_H == 4095:
        Speed_H = ""

    if data[13] & 3:
        Heading = round(data[18]*360/256)
    else:
        Heading = ""

    n = (data[16] & 15)*256 + data[17]
    if n == 2048:            # not available, which is what Stratux sends
        Speed_V = ""
    else:
        if n > 2048:
            n = n - 4096
        Speed_V = n*64

    # keep only the characters a call sign can have, so nothing can break the SBS line
    Callsign = "".join(chr(b) for b in data[20:28] if chr(b) in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")

    if ICAO not in ICAOs:
        ICAOs.append(ICAO)
        Callsigns.append(Callsign)
        squawks.append("")
    AID = ICAOs.index(ICAO)

    Ownship_ICAO = ICAO
    Ownship_Time = time.monotonic()

    TodaysDate=datetime.today().strftime('%Y/%m/%d')
    TodaysTime=datetime.today().strftime('%H:%M:%S')

    SBS ="MSG,%s,111,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,,,,%s" % (MID,AID, ICAO, AID, TodaysDate, TodaysTime+".000", TodaysDate, TodaysTime+".000", Callsign, Altitude, Speed_H, Heading, Latitude, Longitude, Speed_V, squawks[AID], squat)

#----------------------------
def UAT_Passthrough(data):

    global SBS
    global ICAOs
    global Callsigns
    global squawks

    SBS = ""

    # flag + ID + 3 time-of-reception bytes, then an 18-byte (basic) or 34-byte (long) payload.
    # Stratux pads both to 432 bytes; the padding is ignored.
    if data[1] == 31:
        a = 39
    else:
        a = 23
    if len(data) < a:
        return

    MDB = (data[5]&248) >> 3   #message data block type code
    AQ = data[5]&7  # address qualifier

    if data[6]<16:
        ICAO="0"+hex(data[6])[2:].upper()
    else:
        ICAO=hex(data[6])[2:].upper()

    if data[7]<16:
        ICAO=ICAO+"0"+hex(data[7])[2:].upper()
    else:
        ICAO=ICAO+hex(data[7])[2:].upper()

    if data[8]<16:
        ICAO=ICAO+"0"+hex(data[8])[2:].upper()
    else:
        ICAO=ICAO+hex(data[8])[2:].upper()

    # our own aircraft, rebroadcast by a ground station: the ownship report is better while it lasts
    if ICAO == Ownship_ICAO and time.monotonic() - Ownship_Time < OWNSHIP_HOLD:
        return

    # only long payload types 1 and 3 carry the mode status; an all-zero call sign field isn't one
    if data[1]==31 and (MDB == 1 or MDB == 3) and sum(data[22:28]) > 0:
        n = data[22]*256 + data[23]
        emitter = n//1600%40
        Callsign = Callsign_Array[n//40%40]
        Callsign = Callsign + Callsign_Array[n%40]
        n = data[24]*256 + data[25]
        Callsign = Callsign + Callsign_Array[n//1600%40]
        Callsign = Callsign + Callsign_Array[n//40%40]
        Callsign = Callsign + Callsign_Array[n%40]
        n = data[26]*256 + data[27]
        Callsign = Callsign + Callsign_Array[n//1600%40]
        Callsign = Callsign + Callsign_Array[n//40%40]
        Callsign = Callsign + Callsign_Array[n%40]
    else:
        Callsign = ""
        emitter = 8
    Callsign=Callsign.rstrip(" ")

    alt_type = data[14] & 1
    Altitude = data[15]*256+data[16]
    Altitude = Altitude >> 4
    Altitude = (Altitude - 1) * 25 - 1000

    ag_state=(data[17] & 192) >> 6
    if ag_state == 0 or ag_state == 2:
       speed_multiplier = 1
    else:
       speed_multiplier = 4   # multiply by 4 if it's supersonic

    if ag_state <= 1:
        squat = 0
        MID = 4
        N_S = 1
        E_W = 1

        north_speed = (data[17] & 15)*64 + ((data[18] & 252) >> 2) - 1
        if (data[17]&16) != 0:
            north_speed = -north_speed
            N_S = -1

        east_speed = (data[18] & 1)*512 + data[19]*2 + ((data[20] & 128) >> 7) - 1
        if (data[18]&2) != 0:
            east_speed = -east_speed
            E_W = -1

        Speed_H = math.sqrt(north_speed**2 + east_speed**2)
        Speed_H = Speed_H * speed_multiplier
        Heading = (math.atan2(east_speed,north_speed))*180/math.pi

        if Heading>=360:
            Heading = Heading - 360
        elif Heading<0:
            Heading = Heading + 360

    else:                # on ground
        Speed_H = data[17] & 15
        Speed_H = Speed_H*64 + ((data[18] & 252) >> 2) - 1
        north_speed = -1
        east_speed = -1
        Heading = data[19]*2 + ((data[20]&128) >> 7)
        Heading = Heading * 0.703125
        squat = 1
        MID = 1
    Heading = round(Heading)
    Speed_H = round(Speed_H)

    if ag_state != 2:  #VSI only valid if airborne
        Speed_V = (data[20]&31)*16 + ((data[21]&240)>>4) - 1
        Speed_V = Speed_V*64
        if (data[20]&32) > 0:
            Speed_V = -Speed_V
        Speed_V=round(Speed_V)
    else:
        Speed_V = 0

    Latitude = data[9]*32768 + data[10]*128 + ((data[11]&254) >> 1)
    Latitude = Latitude*0.000021457672
    if Latitude > 90:
        Latitude = Latitude - 180
    Longitude = (data[11]&1)*8388608 + data[12]*32768 + data[13]*128 + ((data[14]&254) >> 1)
    Longitude = Longitude*0.000021457672
    if Longitude > 180:
        Longitude = Longitude - 360
    elif Longitude < -180:
        Longitude = Longitude + 360

    if ICAO not in ICAOs:
        ICAOs.append(ICAO)
        if Callsign != None and Callsign[:4].rstrip(" ").isnumeric() == False:  # if it's not blank and doesn't look like a squawk, save it
            Callsigns.append(Callsign)
        else:
            Callsigns.append("")
        squawks.append("")

    idx = ICAOs.index(ICAO)
    squawk = squawks[idx]  # bring in what we had before, if anything

    if Callsign != "":
         if Callsign[:4].rstrip(" ").isnumeric():
             squawk = Callsign[:4].rstrip(" ")
             squawks[idx] = squawk
             if Callsigns[idx] == squawk:   # if we saved the callsign when it was a squawk, kill it and we'll grab it next time
                 Callsigns[idx] = ""
             if Callsign == squawk:   # if we saved the callsign when it was a squawk, kill it and we'll grab it next time
                 Callsign = Callsigns[idx]
    else:
         Callsign = Callsigns[idx]

    AID=idx

    TodaysDate=datetime.today().strftime('%Y/%m/%d')
    TodaysTime=datetime.today().strftime('%H:%M:%S')

    #print("31 %s" % (Callsign.encode('utf-8').hex()))

    #print("%8s, %s, Alt: %5s, Spd: %3s, VSI: %6s, Hdg: %3s, AltT: %s, MDB: %2s, AQ: %s, Squawk: %4s, (%2.7f,%4.7f), Emit: %19s  %s" % (Callsign, ICAO, Altitude, Speed_H, Speed_V, Heading, alt_type, MDB, AQ, squawk, Latitude, Longitude, Emitter_Array[emitter], TodaysTime))

    #print("%8s, %s, Alt: %5s, Spd: %3s, VSI: %6s, Hdg: %3s, AltT: %s, MDB: %2s, AQ: %s, Squawk: %4s, (%2.7f,%4.7f), Emit: %19s  %s" % (Callsign, ICAO, Altitude, Speed_H, Speed_V, Heading, alt_type, MDB, AQ, squawk, Latitude, Longitude, Emitter_Array[emitter], TodaysTime), file=open("/home/pi/SBS","a"))

    SBS ="MSG,%s,111,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,,,,%s" % (MID,AID, ICAO, AID, TodaysDate, TodaysTime+".000", TodaysDate, TodaysTime+".000", Callsign, Altitude, Speed_H, Heading, Latitude, Longitude, Speed_V, squawk, squat)


#----------------------------
def send_output(SBS):
    print("%s" % (SBS))
    SBS=SBS+"\n"
    try:
        global c
        global s
        c.send(SBS.encode())

    except socket.error:
        print("Connection was terminated.  Restarting.")
        print("Waiting for connection...",end='',flush=True)
        s.listen(1)
        c, addr = s.accept()
        print("Connection from:", str(addr))


import socket, sys, math, time
from datetime import datetime

if len(sys.argv) != 3:
  print("%s requires two arguments:  UDP_PORT TCP_PORT." % sys.argv[0])
  quit()

CRC_Table=CRCInit()
CRC=[1, 2]

UDP_IP = "127.0.0.1"
UDP_PORT = int(sys.argv[1])
TCP_PORT = int(sys.argv[2])

print("%s %s" % (UDP_PORT, TCP_PORT))

ICAOs=["ZZZZZZ"]
Callsigns=[""]
squawks=[""]
CurrentIndex=0
SBS=""
Ownship_ICAO=""
Ownship_Time=0
OWNSHIP_HOLD=5   # seconds without an ownship report (no GPS) before 978 reports of our own address are used

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((UDP_IP, UDP_PORT))

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(('', TCP_PORT))

print("Waiting for connection...",end='',flush=True)
s.listen(1)
c, addr = s.accept()
print("Connection from:", str(addr))

# This is the main program loop.  Everything above are the functions
while True:
    data, addr = sock.recvfrom(65535) # Stratux packs several messages per packet, sometimes past 1 KB
    for msg in deframe(data):
        if msg[1] == 31 or msg[1] == 30:   # UAT long and basic reports
           UAT_Passthrough(msg)
        elif msg[1] == 10:                 # ownship report
           Ownship_Report(msg)
        else:
           continue
        if SBS != "":
           send_output(SBS)

