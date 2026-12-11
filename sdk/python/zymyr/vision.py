"""ArUco map localisation from images; never uses simulator ground truth."""
import itertools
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
    best=None
    # ITERATIVE can settle in the wrong minimum for a few coplanar points seen almost
    # head-on (a grounded camera over one small tag); IPPE solves the planar case
    # directly. The lower reprojection error wins; the acceptance threshold is unchanged.
    for flags in (cv2.SOLVEPNP_ITERATIVE, cv2.SOLVEPNP_IPPE):
        try:
            ok, rvec, tvec = cv2.solvePnP(obj,img,matrix,distortion,flags=flags)
        except cv2.error:
            continue
        if not ok: continue
        projected,_=cv2.projectPoints(obj,rvec,tvec,matrix,distortion)
        error=float(np.sqrt(np.mean(np.sum((projected.reshape(-1,2)-img)**2,axis=1))))
        if best is None or error<best[0]: best=(error,rvec,tvec)
    if best is None: return None
    error,rvec,tvec=best
    rotation,_=cv2.Rodrigues(rvec)
    camera_position=(-rotation.T @ tvec).ravel()
    body_rotation=rotation.T @ R_BODY_CAMERA.T
    position=camera_position-body_rotation @ T_BODY_CAMERA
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
        used=seen
        if pose is None and len(seen)>1:
            # One badly located marker (e.g. clipped at the image edge) must not discard
            # the whole frame: retry without each marker in turn, then with single
            # markers, keeping the largest subset that passes the same error threshold.
            for size in sorted({len(seen)-1, 1}, reverse=True):  # bounded: O(markers) solves
                for subset in itertools.combinations(range(len(seen)),size):
                    candidate=solve_map([p for i in subset for p in objects[4*i:4*i+4]],
                                        [p for i in subset for p in pixels[4*i:4*i+4]],matrix,distortion)
                    if candidate is not None and (pose is None or candidate["reprojection_error"]<pose["reprojection_error"]):
                        pose,used=candidate,[seen[i] for i in subset]
                if pose is not None: break
        if pose is None: return None
        pose["ids"]=used
        return pose


def generate_marker(dictionary, marker_id, pixels):
    function=getattr(cv2.aruco,"generateImageMarker",None) or cv2.aruco.drawMarker
    return function(dictionary,marker_id,pixels)
