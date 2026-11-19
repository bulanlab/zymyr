import unittest
try:
    import cv2
    import numpy as np
    from zymyr.vision import MapDetector, marker_corners, solve_map, R_BODY_CAMERA, generate_marker
    AVAILABLE=True
except ImportError:AVAILABLE=False

@unittest.skipUnless(AVAILABLE,"OpenCV and NumPy are required for perception acceptance")
class VisionTests(unittest.TestCase):
    def test_pose_from_projected_corners(self):
        marker=dict(id=0,x=0.,y=0.,size=.3)
        matrix=np.array([[500.,0.,320.],[0.,500.,240.],[0.,0.,1.]])
        world_camera=np.array([.03,-.02,.9])
        rotation=R_BODY_CAMERA.T
        rvec,_=cv2.Rodrigues(rotation)
        tvec=-rotation@world_camera
        points=marker_corners(marker)
        pixels,_=cv2.projectPoints(points,rvec,tvec,matrix,np.zeros(5))
        result=solve_map(points,pixels,matrix,np.zeros(5))
        self.assertIsNotNone(result)
        np.testing.assert_allclose(result["position"],[.03,-.02,1.],atol=1e-5)

    def test_detects_pixels_not_map_only(self):
        marker=dict(id=7,x=0.,y=0.,size=.3)
        detector=MapDetector([marker])
        frame=np.full((480,640),255,dtype=np.uint8)
        frame[160:320,240:400]=generate_marker(detector.dictionary,7,160)
        matrix=np.array([[500.,0.,320.],[0.,500.,240.],[0.,0.,1.]])
        result=detector.process(frame,matrix,np.zeros(5))
        self.assertIsNotNone(result)
        self.assertEqual(result["ids"],[7])
        self.assertIsNone(detector.process(np.full_like(frame,255),matrix,np.zeros(5)))

    def test_unknown_id_is_not_a_map_observation(self):
        detector=MapDetector([dict(id=1,x=0,y=0,size=.3)])
        frame=np.full((480,640),255,dtype=np.uint8)
        frame[160:320,240:400]=generate_marker(detector.dictionary,7,160)
        self.assertIsNone(detector.process(frame,np.eye(3),np.zeros(5)))
