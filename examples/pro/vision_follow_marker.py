"""Pro example: your own computer vision on the drone camera (laptop or Jupyter).

pip install "zymyr[vision]", then open an SSH tunnel to the drone:
    ssh -L 8080:127.0.0.1:8080 pi@zymyr.local
    export ZYMYR_TOKEN=<operator credential from the teacher>
This finds ArUco markers in the camera frame with OpenCV and flies over the one
closest to the image centre. Movement goes through the supervisor as usual.
"""
import cv2
from zymyr import Drone

DICTIONARY = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
DETECTOR = cv2.aruco.ArucoDetector(DICTIONARY, cv2.aruco.DetectorParameters())


def visible_markers(drone):
    image = drone.get_frame().to_array()
    corners, ids, _ = DETECTOR.detectMarkers(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
    if ids is None:
        return []
    h, w = image.shape[:2]
    found = []
    for marker_id, c in zip(ids.flatten(), corners):
        cx, cy = c[0][:, 0].mean(), c[0][:, 1].mean()
        found.append((abs(cx - w / 2) + abs(cy - h / 2), int(marker_id)))
    return sorted(found)


with Drone() as drone:
    drone.takeoff(z=0.8)
    markers = visible_markers(drone)
    print("markers in view:", [m for _, m in markers])
    if markers:
        target = drone.wait_for_marker(markers[0][1], timeout=5)
        if target:
            drone.navigate(target.x, target.y, 0.8, speed=0.3)
            drone.set_led("green")
    drone.land()
