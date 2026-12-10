"""ArUco map localisation from images; never uses simulator ground truth."""
import math
import time
import cv2
import numpy as np


R_BODY_CAMERA = np.array([[0., -1., 0.], [-1., 0., 0.], [0., 0., -1.]])
T_BODY_CAMERA = np.array([0., 0., -0.10])


def marker_corners(marker):
    half = marker["size"] / 2
    # OpenCV order: top-left, top-right, bottom-right, bottom-left.
    points = np.array([[-half,half,0],[half,half,0],[half,-half,0],[-half,-half,0]], dtype=np.float64)
    a = marker.get("yaw", 0)
    c,s=math.cos(a),math.sin(a)
    rotation=np.array([[c,-s,0],[s,c,0],[0,0,1]])
    return points @ rotation.T + np.array([marker["x"],marker["y"],0])


def solve_map(object_points, image_points, matrix, distortion, max_error=2.5):
    obj=np.asarray(object_points,dtype=np.float64).reshape(-1,3)
    img=np.asarray(image_points,dtype=np.float64).reshape(-1,2)
    if len(obj)<4 or not np.isfinite(img).all():
        return None
    try:
        ok, rvec, tvec = cv2.solvePnP(obj,img,matrix,distortion,flags=cv2.SOLVEPNP_ITERATIVE)
    except cv2.error:
        return None
    if not ok: return None
    rotation,_=cv2.Rodrigues(rvec)
    camera_position=(-rotation.T @ tvec).ravel()
    body_rotation=rotation.T @ R_BODY_CAMERA.T
    position=camera_position-body_rotation @ T_BODY_CAMERA
    projected,_=cv2.projectPoints(obj,rvec,tvec,matrix,distortion)
    error=float(np.sqrt(np.mean(np.sum((projected.reshape(-1,2)-img)**2,axis=1))))
    camera_depth=(rotation @ obj.T+tvec)[2]
    if not np.isfinite(position).all() or position[2] <= 0 or np.min(camera_depth)<=0 or error>max_error:
        return None
    yaw=math.atan2(body_rotation[1,0],body_rotation[0,0])
    return dict(position=position, rotation=body_rotation, yaw=yaw, reprojection_error=error)


class MapDetector:
    def __init__(self, markers):
        self.markers={m["id"]:m for m in markers}
        self.dictionary=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        self.detector=cv2.aruco.ArucoDetector(self.dictionary,cv2.aruco.DetectorParameters()) if hasattr(cv2.aruco,"ArucoDetector") else None

    last_ids = ()

    def process(self, image, matrix, distortion):
        corners, ids, _=self.detector.detectMarkers(image) if self.detector else cv2.aruco.detectMarkers(image,self.dictionary)
        self.last_ids = () if ids is None else tuple(int(i) for i in ids.flatten() if int(i) in self.markers)
        if ids is None: return None
        objects, pixels, seen=[],[],[]
        for corner, marker_id in zip(corners,ids.flatten()):
            if int(marker_id) in self.markers:
                objects.extend(marker_corners(self.markers[int(marker_id)]))
                pixels.extend(corner.reshape(4,2))
                seen.append(int(marker_id))
        if not seen: return None
        pose=solve_map(objects,pixels,matrix,distortion)
        if pose is None: return None
        pose["ids"]=seen
        return pose


def generate_marker(dictionary, marker_id, pixels):
    function=getattr(cv2.aruco,"generateImageMarker",None) or cv2.aruco.drawMarker
    return function(dictionary,marker_id,pixels)
