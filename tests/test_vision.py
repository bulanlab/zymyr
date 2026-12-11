import unittest
import math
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


    def test_launch_tag_visible_from_ground_and_takeoff_height(self):
        # Pinned x500 base rests at ~0.227 m; camera is 0.10 m below it.
        # Tag surface is ~0.008 m. Use the actual configured launch cluster and camera FOV:
        # the small tag 0 alone from the ground, tag 0 with its 0.1 m neighbours in flight.
        import json
        from pathlib import Path
        markers = json.loads((Path(__file__).resolve().parents[1]/"config/markers.json").read_text())["markers"]
        marker = next(m for m in markers if m["id"] == 0)
        cluster = [m for m in markers if math.hypot(m["x"], m["y"]) <= .11]
        self.assertEqual(sorted(m["id"] for m in cluster), [0, 45, 46, 47, 48])
        focal = 320 / math.tan(1.6 / 2)
        matrix = np.array([[focal,0.,320.],[0.,focal,240.],[0.,0.,1.]])
        rotation = R_BODY_CAMERA.T
        rvec, _ = cv2.Rodrigues(rotation)

        def render(tags, height):
            frame = np.full((480,640), 255, np.uint8)
            detector = MapDetector(tags)
            for tag in tags:
                source = generate_marker(detector.dictionary, tag["id"], 240)
                pixels, _ = cv2.projectPoints(marker_corners(tag), rvec,
                                             -rotation @ np.array([0.,0.,height]), matrix, np.zeros(5))
                pixels = pixels.reshape(4,2).astype(np.float32)
                self.assertTrue(np.all(pixels > [10,10]) and np.all(pixels < [630,470]), (tag["id"], height))
                transform = cv2.getPerspectiveTransform(np.float32([[0,0],[239,0],[239,239],[0,239]]), pixels)
                frame = np.minimum(frame, cv2.warpPerspective(source, transform, (640,480),
                                                              flags=cv2.INTER_NEAREST, borderValue=255))
            return detector.process(frame, matrix, np.zeros(5))

        for height, tags in ((.12, [marker]), (.3, cluster), (.8, cluster), (1.4, cluster)):
            pose = render(tags, height)
            self.assertIsNotNone(pose, height)
            self.assertEqual(sorted(pose["ids"]), sorted(m["id"] for m in tags))
            self.assertAlmostEqual(pose["position"][2], height+.10, delta=.07)
        # Former 0.30 m tag is clipped by the vertical FOV while grounded.
        old = dict(marker, size=.30)
        pixels, _ = cv2.projectPoints(marker_corners(old), rvec,
                                     -rotation @ np.array([0.,0.,.12]), matrix, np.zeros(5))
        self.assertTrue(np.any(pixels[:,:,1] < 0) or np.any(pixels[:,:,1] >= 480))

    def test_small_corner_tag_detected_from_ground_and_mission_height(self):
        # Corner tags are 0.06 m so a grounded camera still sees one whole tag after
        # a few centimetres of landing drift; they must still be found in flight.
        import json
        from pathlib import Path
        markers = json.loads((Path(__file__).resolve().parents[1]/"config/markers.json").read_text())["markers"]
        marker = next(m for m in markers if m["id"] == 1)
        detector = MapDetector([marker])
        focal = 320 / math.tan(1.6 / 2)
        matrix = np.array([[focal,0.,320.],[0.,focal,240.],[0.,0.,1.]])
        source = generate_marker(detector.dictionary, marker["id"], 240)
        rotation = R_BODY_CAMERA.T
        rvec, _ = cv2.Rodrigues(rotation)
        for dx, height in ((.04, .127), (0., .127), (.1, .7), (0., .7)):
            camera = np.array([marker["x"] + dx, marker["y"], height])
            pixels, _ = cv2.projectPoints(marker_corners(marker), rvec,
                                         -rotation @ camera, matrix, np.zeros(5))
            pixels = pixels.reshape(4,2).astype(np.float32)
            transform = cv2.getPerspectiveTransform(np.float32([[0,0],[239,0],[239,239],[0,239]]), pixels)
            frame = cv2.warpPerspective(source, transform, (640,480),
                                        flags=cv2.INTER_LINEAR, borderValue=255)
            pose = detector.process(frame, matrix, np.zeros(5))
            self.assertIsNotNone(pose, (dx, height))
            self.assertEqual(pose["ids"], [1])
            self.assertAlmostEqual(pose["position"][0], camera[0], delta=.03)
            self.assertAlmostEqual(pose["position"][1], camera[1], delta=.03)
            self.assertAlmostEqual(pose["position"][2], height+.10, delta=.07)

    def test_one_misplaced_marker_does_not_discard_the_frame(self):
        # SITL run 48728679222: grounded at a corner, tag 1 plus a neighbour clipped at
        # the image edge; the joint solve failed the 2.5 px check on every frame.
        import json
        from pathlib import Path
        markers = json.loads((Path(__file__).resolve().parents[1]/"config/markers.json").read_text())["markers"]
        good = next(m for m in markers if m["id"] == 1)
        bad = dict(next(m for m in markers if m["id"] == 32))
        focal = 320 / math.tan(1.6 / 2)
        matrix = np.array([[focal,0.,320.],[0.,focal,240.],[0.,0.,1.]])
        rotation = R_BODY_CAMERA.T
        rvec, _ = cv2.Rodrigues(rotation)
        camera = np.array([good["x"]-.02, good["y"]+.01, .3])
        frame = np.full((480,640), 255, np.uint8)
        detector = MapDetector([good, bad])
        # Render the neighbour 3 cm away from where the map says it is.
        for tag, shift in ((good, 0.), (bad, .03)):
            source = generate_marker(detector.dictionary, tag["id"], 240)
            placed = dict(tag, x=tag["x"]+shift)
            pixels, _ = cv2.projectPoints(marker_corners(placed), rvec, -rotation @ camera, matrix, np.zeros(5))
            transform = cv2.getPerspectiveTransform(np.float32([[0,0],[239,0],[239,239],[0,239]]),
                                                    pixels.reshape(4,2).astype(np.float32))
            frame = np.minimum(frame, cv2.warpPerspective(source, transform, (640,480),
                                                          flags=cv2.INTER_LINEAR, borderValue=255))
        pose = detector.process(frame, matrix, np.zeros(5))
        self.assertIsNotNone(pose)
        self.assertLessEqual(pose["reprojection_error"], 2.5)
        self.assertAlmostEqual(pose["position"][0], camera[0], delta=.02)
        self.assertAlmostEqual(pose["position"][1], camera[1], delta=.02)
