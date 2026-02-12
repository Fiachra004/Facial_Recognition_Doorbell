from serial import Serial, SerialException

from logger import Logger

ON_RASPBERRY_PI = False  # Needs to be changed depending on platform

if ON_RASPBERRY_PI:
    SERIAL_PORT = ""
else:
    SERIAL_PORT = "COM3"


class SensorManager:
    def __init__(self, baud_rate=9600, serial_port=SERIAL_PORT):
        self.baud_rate = baud_rate
        self.serial_port = serial_port
        self.button_pressed = False
        self.motion_detected = False

        try:
            self.channel = Serial(self.serial_port, self.baud_rate, timeout=0)
            self.clear_buffers()

            self.disabled = False
            Logger.info("Serial communication with sensors initialised.")
        except SerialException:
            self.disabled = True
            Logger.critical("Serial communication with sensors failed to initialise.")

    def clear_buffers(self):
        self.channel.reset_input_buffer()
        self.channel.reset_output_buffer()

    def get_sensor_data(self):
        if self.disabled:
            return

        # Check for any data received since last check
        while self.channel.in_waiting > 0:
            line = self.channel.readline().decode("utf-8").strip()

            line_split = line.split(":")

            if len(line_split) != 2:
                Logger.warning("Invalid data format from sensor")
                continue

            Logger.debug("Data from sensor > " + line)

            match line_split[0]:
                case "button":
                    if line_split[1] == "pressed":
                        self.button_pressed = True
                case "motion":
                    if line_split[1] == "present":
                        self.motion_detected = True
                    else:
                        self.motion_detected = False

        self.clear_buffers()

    def is_button_pressed(self):
        if self.button_pressed:
            self.button_pressed = False
            return True

        return False

    def is_motion_detected(self):
        return self.motion_detected
