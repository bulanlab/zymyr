"""Camera-based map pose and external-vision measurements for PX4."""
import json
import math
import os
import time
import cv2
import numpy as np
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image, CameraInfo
from std_msgs.msg import String
from px4_msgs.msg import VehicleOdometry
from zymyr.vision import MapDetector
from .backend import topic


def quaternion(rotation):
    """Return a normalized Hamilton quaternion (w, x, y, z)."""
    rvec,_=cv2.Rodrigues(rotation)
    angle=float(np.linalg.norm(rvec))
    if angle<1e-9:return [1.,0.,0.,0.]
    vector=rvec.ravel()/angle*math.sin(angle/2)
    return [math.cos(angle/2),*map(float,vector)]


class VisionNode(Node):
    def __init__(self):
        super().__init__("zymyr_map_vision")
        with open(os.environ.get("ZYMYR_MAP","/opt/zymyr/config/markers.json")) as stream:
            self.map=json.load(stream)
        self.detector=MapDetector(self.map["markers"])
        self.matrix=None
        self.distortion=None
        self.last_stamp=0
        self.out=self.create_publisher(String,"/zymyr/vision",10)
        self.odom=self.create_publisher(VehicleOdometry,topic("in","vehicle_visual_odometry",VehicleOdometry),10)
        # Reliable, shallow queue: ~0.9 MB RGB frames are split into many DDS
        # fragments; best effort drops a whole frame when one fragment is lost
        # under CI load. The 0.3 s age gate below still discards late frames.
        frames=QoSProfile(depth=2,reliability=ReliabilityPolicy.RELIABLE,history=HistoryPolicy.KEEP_LAST)
        self.create_subscription(CameraInfo,"/zymyr/down/camera_info",self.info,frames)
        self.create_subscription(Image,"/zymyr/down/image",self.image,frames)
        # Read-only counters, logged once per wall second; they never gate a pose.
        self.reset_stats()
        self.create_timer(1.0,self.report,clock=Clock(clock_type=ClockType.STEADY_TIME))

    def report(self):
        stats=dict(self.stats,ids={str(k):v for k,v in self.stats["ids"].items()})
        stamps=stats.pop("stamps")
        gaps=[b-a for a,b in zip(stamps,stamps[1:])]
        stats.update(sim_span=round((stamps[-1]-stamps[0])/1e9,3) if len(stamps)>1 else 0.,
                     sim_gap_max=round(max(gaps)/1e9,3) if gaps else None,
                     proc_ms_avg=round(sum(stats["proc_ms"])/len(stats["proc_ms"]),1) if stats["proc_ms"] else None,
                     proc_ms_max=round(max(stats["proc_ms"]),1) if stats["proc_ms"] else None)
        stats.pop("proc_ms")
        print(json.dumps(dict(event="vision_stats",**stats)),flush=True)
        self.reset_stats()

    def reset_stats(self):
        self.stats=dict(frames=0,stale=0,max_age=0.,no_marker=0,pnp_rejected=0,published=0,ids={},stamps=[],proc_ms=[])

    def info(self,msg):
        self.matrix=np.array(msg.k).reshape(3,3)
        self.distortion=np.array(msg.d) if msg.d else np.zeros(5)

    def image(self,msg):
        if self.matrix is None:return
        stamp=msg.header.stamp.sec*1_000_000_000+msg.header.stamp.nanosec
        age=(self.get_clock().now().nanoseconds-stamp)/1e9
        self.stats["frames"]+=1
        self.stats["stamps"].append(stamp)
        started=time.perf_counter()
        self.stats["max_age"]=max(self.stats["max_age"],round(age,3))
        if stamp<=self.last_stamp or not 0<=age<=0.3:
            self.stats["stale"]+=1
            return
        self.last_stamp=stamp
        channels={"rgb8":3,"bgr8":3,"mono8":1}.get(msg.encoding)
        if not channels:return
        rows=np.frombuffer(bytes(msg.data),dtype=np.uint8).reshape(msg.height,msg.step)
        frame=rows[:,:msg.width*channels].reshape(msg.height,msg.width,channels)
        if channels==3:
            frame=cv2.cvtColor(frame,cv2.COLOR_RGB2GRAY if msg.encoding=="rgb8" else cv2.COLOR_BGR2GRAY)
        else:frame=frame[:,:,0]
        pose=self.detector.process(frame,self.matrix,self.distortion)
        for marker_id in self.detector.last_ids:
            self.stats["ids"][marker_id]=self.stats["ids"].get(marker_id,0)+1
        self.stats["proc_ms"].append((time.perf_counter()-started)*1000)
        if pose is None:
            self.stats["no_marker" if not self.detector.last_ids else "pnp_rejected"]+=1
            return
        self.stats["published"]+=1
        markers=[dict(id=i,x=self.detector.markers[i]["x"],y=self.detector.markers[i]["y"]) for i in pose["ids"]]
        self.out.publish(String(data=json.dumps(dict(position=pose["position"].tolist(),yaw=pose["yaw"],
                                      age=age,markers=markers,reprojection_error=pose["reprojection_error"]))))
        enu_ned=np.array([[0.,1.,0.],[1.,0.,0.],[0.,0.,-1.]])
        flu_frd=np.diag([1.,-1.,-1.])
        msg_out=VehicleOdometry()
        msg_out.timestamp=time.time_ns()//1000
        msg_out.timestamp_sample=msg_out.timestamp-int(age*1_000_000)
        msg_out.pose_frame=VehicleOdometry.POSE_FRAME_NED
        msg_out.position=list(map(float,enu_ned @ pose["position"]))
        msg_out.q=quaternion(enu_ned @ pose["rotation"] @ flu_frd)
        msg_out.velocity=[math.nan]*3
        msg_out.angular_velocity=[math.nan]*3
        msg_out.position_variance=[0.02**2,0.02**2,0.04**2]
        msg_out.orientation_variance=[0.05**2]*3
        msg_out.quality=80
        # These noise assumptions are engineering defaults, not calibrated accuracy claims.
        self.odom.publish(msg_out)


def main():
    rclpy.init()
    node=VisionNode()
    try:rclpy.spin(node)
    finally:node.destroy_node();rclpy.shutdown()
