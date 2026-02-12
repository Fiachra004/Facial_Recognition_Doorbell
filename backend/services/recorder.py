from datetime import datetime
import os
import time

import cv2
from logger import Logger


class Recorder:
    def __init__(self, recording_dir="recordings", max_files=5, fps=3, time_limit=15):
        self.recording_dir = recording_dir
        self.max_files = max_files
        self.fps = fps
        self.time_limit = time_limit
        self.is_recording = False
        self.time_recording_start = None
        self.video = None

        os.makedirs(self.recording_dir, exist_ok=True)

        # Remove empty video files
        for root_dir, _, filenames in os.walk(self.recording_dir):
            for filename in filenames:
                video_path = os.path.join(root_dir, filename)

                if os.path.getsize(video_path) == 0:
                    os.remove(video_path)
                    Logger.info(f"Removed empty video file at '{video_path}'")

    def start_recording(self, frame):
        if self.is_recording:
            return

        filenames = sorted(os.listdir(self.recording_dir))
        number_of_recordings = len(filenames)

        for i in range(0, number_of_recordings - self.max_files + 1):
            os.remove(os.path.join(self.recording_dir, filenames[i]))
            Logger.info(f"Removed old recording '{filenames[i]}'")

        Logger.info("Recording started...")

        # Get current time for both filename and metadata
        current_time = datetime.now()
        filename = current_time.strftime("%Y-%m-%d_%H-%M-%S.webm")
        filename = os.path.join(self.recording_dir, filename)
        height, width, _ = frame.shape

        self.is_recording = True
        self.time_recording_start = time.time()

        open(filename, "wb").close()

        # Use mp4 format
        fourcc = cv2.VideoWriter_fourcc("V", "P", "8", "0")
        self.video = cv2.VideoWriter(filename, fourcc, self.fps, (width, height))
        self.video.write(frame)

        # Ensure the file's modification time matches the actual recording time
        # This will be used for sorting and displaying the correct date
        os.utime(filename, (time.time(), time.time()))

    def record(self, frame):
        if not self.is_recording:
            return

        self.video.write(frame)

        if time.time() - self.time_recording_start > self.time_limit:
            self.is_recording = False
            self.video.release()

            Logger.info("Recording saved")
