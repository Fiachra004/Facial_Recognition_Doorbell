from flask_socketio import SocketIO

from queue import Queue
from threading import Lock

# Shared data between threads

camera_frames = Queue()
# Only one thread can access lock, use it to make sure
# only one thread is accessing the above variable
camera_frame_lock = Lock()

user_notification_data = []
user_notification_data_lock = Lock()

socketio = SocketIO()


def peek_camera_frame():
    with camera_frame_lock:
        if not camera_frames.empty():
            newest_frame = camera_frames.get()
            camera_frames.put(newest_frame)

            return newest_frame

        return None


def put_camera_frame(frame):
    with camera_frame_lock:
        if camera_frames.empty():
            camera_frames.put(frame)
        else:
            while not camera_frames.empty():
                camera_frames.get()

            camera_frames.put(frame)
