"""Create a visible status sphere using Gazebo server services."""
import json
import subprocess
import rclpy
from rclpy.node import Node
from std_msgs.msg import String

COLORS={"red":"1 0 0 1","green":"0 1 0 1","blue":"0 0 1 1","white":"1 1 1 1","off":"0 0 0 1"}

class LedNode(Node):
    def __init__(self):
        super().__init__("zymyr_sim_led")
        self.created=False
        self.create_subscription(String,"/zymyr/led",self.receive,10)

    def service(self,name,kind,request):
        result=subprocess.run(["gz","service","-s","/world/zymyr_cage/"+name,
            "--reqtype",kind,"--reptype","gz.msgs.Boolean","--timeout","1000","--req",request],
            check=True,timeout=2,capture_output=True,text=True)
        if "true" not in result.stdout:raise RuntimeError(result.stdout+result.stderr)

    def receive(self,msg):
        if msg.data not in COLORS:return
        try:
            if self.created:
                self.service("remove","gz.msgs.Entity",'name: "zymyr_led", type: MODEL')
                self.created=False
            color=COLORS[msg.data]
            sdf=f'<sdf version="1.9"><model name="zymyr_led"><static>true</static><pose>1.8 1.8 0.3 0 0 0</pose><link name="link"><visual name="visual"><geometry><sphere><radius>0.08</radius></sphere></geometry><material><ambient>{color}</ambient><diffuse>{color}</diffuse></material></visual></link></model></sdf>'
            self.service("create","gz.msgs.EntityFactory","sdf: "+json.dumps(sdf))
            self.created=True
        except (subprocess.SubprocessError,OSError,RuntimeError) as exc:
            self.get_logger().error("Gazebo LED marker request failed: "+str(exc))


def main():
    rclpy.init();node=LedNode()
    try:rclpy.spin(node)
    finally:node.destroy_node();rclpy.shutdown()
