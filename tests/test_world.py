import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
try:
    from tools.generate_world import generate, add_box, batch_floor_visuals
    AVAILABLE=True
except ImportError:AVAILABLE=False

@unittest.skipUnless(AVAILABLE,"OpenCV is required")
class WorldTests(unittest.TestCase):
    def test_world_and_camera_are_generated_idempotently(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'worlds').mkdir();(root/'models/x500_flow').mkdir(parents=True)
            (root/'worlds/default.sdf').write_text('<sdf version="1.9"><world name="default"><scene><shadows>true</shadows></scene><light name="sun" type="directional"><cast_shadows>true</cast_shadows></light></world></sdf>')
            (root/'server.config').write_text(
                '<server_config><plugins>'
                '<plugin entity_name="*" entity_type="world" filename="libGstCameraSystem.so" name="custom::GstCameraSystem"/>'
                '<plugin entity_name="*" entity_type="world" filename="gz-sim-imu-system" name="gz::sim::systems::Imu"/>'
                '<plugin entity_name="*" entity_type="world" filename="libOpticalFlowSystem.so" name="custom::OpticalFlowSystem"/>'
                '<plugin entity_name="*" entity_type="world" filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>ogre2</render_engine></plugin>'
                '</plugins></server_config>')
            model=root/'models/x500_flow/model.sdf'
            model.write_text('<sdf version="1.9"><model name="x500_flow"><link name="base_link"/></model></sdf>')
            config=root/'map.json'
            config.write_text(json.dumps(dict(markers=[dict(id=0,x=0,y=0,size=.3)])))
            for _ in range(2):generate(root,root/'out',config)
            self.assertEqual(len(ET.parse(model).findall('.//sensor[@name="down"]')),1)
            # RGB: Gazebo's L8 output was not decodable by ArUco in real SITL (run 27ff393).
            down=ET.parse(model).find('.//sensor[@name="down"]')
            self.assertEqual(down.findtext('camera/image/format'),'R8G8B8')
            self.assertEqual((down.findtext('camera/image/width'),down.findtext('camera/image/height'),
                              down.findtext('camera/horizontal_fov'),down.findtext('update_rate')),('640','480','1.6','15'))
            # 15 Hz (67 ms) stays well inside EKF2's 200 ms external-vision timeout while
            # halving CPU-only rendering and image traffic that set the real-time factor.
            world=ET.parse(root/'out/cage.sdf')
            self.assertEqual(world.findtext("world/scene/shadows"), "false")
            self.assertEqual(world.findtext("world/light/cast_shadows"), "false")
            self.assertIsNotNone(world.find('.//model[@name="roof"]/link/collision'))
            self.assertIsNotNone(world.find('.//model[@name="floor_markings"]'))

            self.assertIsNotNone(world.find('.//plugin[@name="gz::sim::systems::Imu"]'))
            self.assertEqual(len(world.findall('.//plugin[@name="custom::OpticalFlowSystem"]')),1)
            self.assertEqual(world.find('.//plugin/render_engine').text,'ogre2')
            self.assertTrue(all('entity_type' not in p.attrib for p in world.findall('.//plugin')))

            self.assertIsNone(world.find('.//plugin[@name="custom::GstCameraSystem"]'))
            poses = ET.parse(model).findall('.//plugin[@name="gz::sim::systems::PosePublisher"]')
            self.assertEqual(len(poses), 1)
            self.assertEqual(poses[0].findtext('publish_model_pose'), 'true')
            self.assertEqual(poses[0].findtext('publish_link_pose'), 'false')
            self.assertEqual(poses[0].findtext('use_pose_vector_msg'), 'true')

    def test_batched_boxes_preserve_geometry_and_material(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            world = ET.Element("world")
            add_box(world, "tag_0_white", (.6, -.6, .004), (.39, .39, .004), "1 1 1 1")
            add_box(world, "tag_0_0_0", (.475, -.475, .007), (.05, .05, .002), "0 0 0 1")
            add_box(world, "wall", (2, 0, 1), (.05, 4, 2), "1 1 1 1", True)
            batch_floor_visuals(world, root)
            self.assertEqual(len(world.findall("model")), 2)
            self.assertIsNotNone(world.find("model[@name='wall']/link/collision"))
            model = world.find("model[@name='floor_markings']")
            self.assertEqual(len(model.findall("link/visual")), 2)
            self.assertIsNone(model.find("link/collision"))
            for visual, expected in zip(model.findall("link/visual"),
                    [((.405, -.795, .002), (.795, -.405, .006)),
                     ((.45, -.5, .006), (.5, -.45, .008))]):
                from urllib.parse import urlparse, unquote
                path = Path(unquote(urlparse(visual.findtext("geometry/mesh/uri")).path))
                rows = path.read_text().splitlines()
                self.assertIn("usemtl floor", rows)
                self.assertIn("Kd " + visual.findtext("material/diffuse").rsplit(" ", 1)[0],
                              path.with_suffix(".mtl").read_text())
                vertices = [tuple(map(float, r.split()[1:])) for r in rows if r.startswith("v ")]
                self.assertEqual(len(vertices), 8)
                self.assertEqual(sum(r.startswith("f ") for r in rows), 12)
                for axis in range(3):
                    self.assertAlmostEqual(min(v[axis] for v in vertices), expected[0][axis])
                    self.assertAlmostEqual(max(v[axis] for v in vertices), expected[1][axis])
                # Every triangle winds outward, agreeing with its flat normal.
                import numpy as np
                normals = [tuple(map(float, r.split()[1:])) for r in rows if r.startswith("vn ")]
                for row in (r for r in rows if r.startswith("f ")):
                    pairs = [tuple(map(int, v.split("//"))) for v in row.split()[1:]]
                    a, b, c = [np.array(vertices[v-1]) for v, n in pairs]
                    self.assertGreater(np.dot(np.cross(b-a, c-a), normals[pairs[0][1]-1]), 0)
