from logger import Logger

LIBRARY = "cv2"  # Edit string to cv2 if you are working on a personal laptop, else literally anything else if on pi

if LIBRARY == "cv2":
    import cv2

    class Camera:
        def __init__(self):
            try:
                self.camera = cv2.VideoCapture(0)
            except Exception:
                Logger.critical("Failed to initialise camera")
                self.camera = None

        def get_frame(self):
            if self.camera is None:
                return None

            has_frame, frame = self.camera.read()

            if has_frame:
                return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            return None

else:
    import cv2
    from picamera2 import Picamera2

    class Camera:
        def __init__(self):
            try:
                # Initialise Picamera object with basic config, using main image stream
                self.camera = Picamera2()
                config = self.camera.create_preview_configuration()
                self.camera.configure(config)
                self.camera.start()
            except Exception:
                Logger.critical("Failed to initialise camera")
                self.camera = None

        def get_frame(self):
            if self.camera is None:
                return None
            try:
                # capture_array() returns a BGR format
                raw_frame = self.camera.capture_array()
                # Convert BGR to RGB
                rgb_frame = cv2.cvtColor(raw_frame, cv2.COLOR_BGR2RGB)

                return rgb_frame
            except Exception:
                return None
