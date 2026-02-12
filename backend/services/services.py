import time

import cv2

from services.camera import Camera

from services.face import FaceDetector
from services.network import NetworkManager
from services.notifications import NotificationManager
from logger import Logger
from services.recorder import Recorder
from services.sensors import SensorManager
import shared

# Runs all required services outside of web, such as camera

DOMAIN = "myraspberrypi6server"  # https://myraspberrypi6server.duckdns.org
TOKEN = "2bb9f398-e4b8-4a93-b559-1febeaf556b2"
PORT = 7443


def run_services(vapid_private_key):
    camera = Camera()
    network = NetworkManager(PORT, DOMAIN, TOKEN)
    notification_manager = NotificationManager(vapid_private_key)
    face = FaceDetector()
    recorder = Recorder()
    sensors = SensorManager()

    Logger.info("Finished initialising tasks")

    while True:
        network.update_ddns()
        sensors.get_sensor_data()

        if sensors.is_button_pressed():
            notification_manager.new_notification(
                "Doorbell!", "Someone is ringing the doorbell."
            )

        frame = camera.get_frame()

        if frame is None:
            Logger.critical("Failed to get frame from camera")
            time.sleep(0.1)
            continue

        result = face.detect_faces(frame)

        if result is not None:
            frame = result[0]
            names = result[1]

            if len(names) != 0:
                notification_manager.new_notification(
                    "People at Front Door",
                    "These people have been recognised: " + ", ".join(names),
                    with_cooldown=True,
                )

        if sensors.is_motion_detected():
            recorder.start_recording(frame)

        recorder.record(frame)

        _, encoded_frame = cv2.imencode(".jpg", frame)
        frame_bytes = encoded_frame.tobytes()

        # Add newest frame to queue safely
        # since it could be accessed by another thread
        shared.put_camera_frame(frame_bytes)
