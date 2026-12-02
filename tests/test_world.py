import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
try:
    from tools.generate_world import generate
    AVAILABLE=True
except ImportError:AVAILABLE=False

@unittest.skipUnless(AVAILABLE,"OpenCV is required")
class WorldTests(unittest.TestCase):
    def test_world_and_camera_are_generated_idempotently(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'worlds').mkdir();(root/'models/x500_flow').mkdir(parents=True)
            (root/'worlds/default.sdf').write_text('<sdf version="1.9"><world name="default"/></sdf>')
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
            world=ET.parse(root/'out/cage.sdf')
            self.assertIsNotNone(world.find('.//model[@name="roof"]/link/collision'))
            self.assertIsNotNone(world.find('.//model[@name="tag_0_white"]'))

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
