import os
import pickle

import cv2
import face_recognition as fr
import numpy as np

from logger import Logger

IMAGE_TYPES = (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff")


class FaceDetector:
    def __init__(self, cv_scaler=1, dataset_dir="dataset", image_types=IMAGE_TYPES):
        Logger.info("Loading face encodings...")

        self.enabled = True
        self.cv_scaler = max(1, min(round(cv_scaler), 4))  # Clamp between 1 and 4
        self.dataset_dir = dataset_dir
        self.encodings_path = os.path.join(self.dataset_dir, "encodings.pickle")
        self.index_path = os.path.join(self.dataset_dir, "index")
        self.image_types = image_types

        os.makedirs(dataset_dir, exist_ok=True)

        image_paths = self.list_images(dataset_dir, self.image_types)

        with open(self.index_path, "a+") as file:
            file.seek(0)
            indexed_images = file.read().strip().split("\n")

        if (image_paths != indexed_images) or not os.path.exists(self.encodings_path):
            self.calculate_encodings(image_paths)

        with open(self.encodings_path, "rb") as file:
            data = pickle.loads(file.read())

        self.known_face_encodings = data["encodings"]
        self.known_face_names = data["names"]

        if len(self.known_face_encodings) == 0:
            Logger.warning("Face recognition disabled. No faces found")
            self.enabled = False
        else:
            Logger.info("Face recognition setup successfully")

    def calculate_encodings(self, image_paths):
        Logger.info("Change detected in face dataset. Recalculating encodings...")

        known_encodings = []
        known_names = []

        for i, image_path in enumerate(image_paths):
            Logger.info(f"Processing image {i + 1}/{len(image_paths)}")

            name = image_path.split(os.path.sep)[-2]

            image = cv2.imread(image_path)
            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

            boxes = fr.face_locations(rgb, model="hog")
            encodings = fr.face_encodings(rgb, boxes)

            for encoding in encodings:
                known_encodings.append(encoding)
                known_names.append(name)

        Logger.info("Serializing encodings...")

        data = {"encodings": known_encodings, "names": known_names}

        with open(self.encodings_path, "wb") as file:
            file.write(pickle.dumps(data))

        with open(self.index_path, "w") as file:
            for image_path in image_paths:
                file.write(image_path + "\n")

        Logger.info("Training complete. Encodings saved to 'encodings.pickle'")

    def detect_faces(self, frame):
        if not self.enabled:
            return None

        # Resize the frame to increase performance
        frame = cv2.resize(
            frame, (0, 0), fx=(1 / self.cv_scaler), fy=(1 / self.cv_scaler)
        )

        face_locations = fr.face_locations(frame)
        face_encodings = fr.face_encodings(frame, face_locations, model="large")

        face_names = []

        for face_encoding in face_encodings:
            matches = fr.compare_faces(self.known_face_encodings, face_encoding)
            name = "Unknown"

            # Use the known face with the smallest distance to the new face
            face_distances = fr.face_distance(self.known_face_encodings, face_encoding)
            best_match_index = np.argmin(face_distances)

            if matches[best_match_index]:
                name = self.known_face_names[best_match_index]

            face_names.append(name)

        # Display results in frame
        for (top, right, bottom, left), name in zip(face_locations, face_names):
            # Account for scaling image from earlier
            top *= self.cv_scaler
            right *= self.cv_scaler
            bottom *= self.cv_scaler
            left *= self.cv_scaler

            # Draw a box around the face
            cv2.rectangle(frame, (left, top), (right, bottom), (244, 42, 3), 3)

            # Draw a label with a name below the face
            cv2.rectangle(
                frame, (left - 3, top - 35), (right + 3, top), (244, 42, 3), cv2.FILLED
            )
            font = cv2.FONT_HERSHEY_DUPLEX
            cv2.putText(frame, name, (left + 6, top - 6), font, 1.0, (255, 255, 255), 1)

        return frame, face_names

    def list_images(self, base_path, image_types):
        image_paths = []

        for root_dir, _, filenames in os.walk(base_path):
            for filename in filenames:
                extension = filename[filename.rfind(".") :].lower()

                if extension.endswith(image_types):
                    image_path = os.path.join(root_dir, filename)
                    image_paths.append(image_path)

        return image_paths
