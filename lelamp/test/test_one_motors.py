import time
import serial

def scan_all_servo_ids():
    """Scan all online servo IDs (1~10) and print them out"""
    PORT = "/dev/ttyACM0"
    BAUDRATE = 1000000
    
    print("="*50)
    print("Scanning all online servo IDs...")
    print("="*50)
    
    try:
        ser = serial.Serial(PORT, BAUDRATE, timeout=0.1)
        time.sleep(0.2)
    except Exception as e:
        print(f"Failed to open serial port: {e}")
        return

    # Scan ID 1 ~ 10
    online_ids = []
    for servo_id in range(1, 11):
        # Servo Ping command
        buf = [0xFF, 0xFF, servo_id, 0x02, 0x01]
        checksum = ~sum(buf[2:]) & 0xFF
        buf.append(checksum)
        
        ser.write(bytearray(buf))
        response = ser.read(8)
        
        # Has response = online
        if len(response) >= 6:
            online_ids.append(servo_id)
            print(f"? Online Servo ID: {servo_id}")

    ser.close()
    print("="*50)
    if online_ids:
        print(f"Final Result: Currently connected servo IDs = {online_ids}")
    else:
        print("No servos detected! Check wiring/power supply")
    print("="*50)

if __name__ == "__main__":
    scan_all_servo_ids()
