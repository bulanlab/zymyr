from setuptools import setup
setup(name="zymyr_bridge",version="0.1.0",packages=["zymyr_bridge"],
      data_files=[("share/ament_index/resource_index/packages",["resource/zymyr_bridge"]),
                  ("share/zymyr_bridge",["package.xml"])],
      entry_points={"console_scripts":["vision = zymyr_bridge.vision_node:main","led = zymyr_bridge.led_node:main","camera = zymyr_bridge.camera_feed:main","student_api = zymyr_bridge.student_api:main"]})
