"""ROS 2 PX4 backend. SITL acceptance required before hardware enablement."""
import json
import math
import os
from pathlib import Path
import threading
import time
import rclpy
from rclpy.qos import qos_profile_sensor_data
from px4_msgs.msg import (BatteryStatus, VehicleLocalPosition, VehicleStatus,
    VehicleLandDetected, OffboardControlMode, TrajectorySetpoint, VehicleCommand,
    VehicleCommandAck, EstimatorStatusFlags)
from std_msgs.msg import String
from zymyr.core import FlightError, Telemetry
from .readiness import position_ready


def topic(direction, name, cls):
    version=getattr(cls,"MESSAGE_VERSION",0)
    return "/fmu/"+direction+"/"+name+("_v"+str(version) if version else "")


class PX4Backend:
    def __init__(self):
        rclpy.init()
        self.node=rclpy.create_node("zymyr_px4_bridge")
        self.lock=threading.RLock()
        self.t=Telemetry()
        self.fresh={}
        self.stamps={}
        self.target=(0.,0.,0.)
        self.yaw=0.
        self.start=None
        self.last_request=0.
        self.active=False
        self.engaged=False
        self.landing=False
        self.last_ack=None
        self.markers={}
        self.reset_counters=None
        self.reset_detected=False
        self.attitude_aligned=False
        self.external_position_fused=False
        self.external_height_fused=False
        self.last_supervisor_tick=time.monotonic()
        self.map_valid_until=0.
        self.pose_map=None
        self.offset=(0.,0.,0.)
        self.map_yaw_offset=0.
        self.map_aligned=False
        self.pub_mode=self.node.create_publisher(OffboardControlMode,topic("in","offboard_control_mode",OffboardControlMode),10)
        self.pub_target=self.node.create_publisher(TrajectorySetpoint,topic("in","trajectory_setpoint",TrajectorySetpoint),10)
        self.pub_command=self.node.create_publisher(VehicleCommand,topic("in","vehicle_command",VehicleCommand),10)
        self.pub_led=self.node.create_publisher(String,"/zymyr/led",10)
        for cls,name,callback in [(VehicleLocalPosition,"vehicle_local_position",self.position),
                (VehicleStatus,"vehicle_status",self.status),(VehicleLandDetected,"vehicle_land_detected",self.land_state),
                (BatteryStatus,"battery_status",self.battery),
                (EstimatorStatusFlags,"estimator_status_flags",self.estimator),(VehicleCommandAck,"vehicle_command_ack",self.ack)]:
            self.node.create_subscription(cls,topic("out",name,cls),self.wrap(name,callback),qos_profile_sensor_data)
        self.node.create_subscription(String,"/zymyr/vision",self.vision,10)
        self.raw=(0.,0.,0.)
        self.raw_yaw=0.
        self.node.create_timer(0.05,self.pump)
        self.executor=rclpy.executors.SingleThreadedExecutor()
        self.executor.add_node(self.node)
        self.thread=threading.Thread(target=self.executor.spin,daemon=True)
        self.thread.start()

    def wrap(self,name,callback):
        def receive(msg):
            with self.lock:
                if msg.timestamp <= self.stamps.get(name,0): return
                self.stamps[name]=msg.timestamp
                self.fresh[name]=time.monotonic()
                callback(msg)
        return receive

    def position(self,msg):
        self.raw=(msg.y,msg.x,-msg.z)
        self.raw_yaw=math.pi/2-msg.heading
        counters=(msg.xy_reset_counter,msg.z_reset_counter,msg.heading_reset_counter)
        if self.reset_counters is not None and counters != self.reset_counters and self.active:
            self.reset_detected=True
        self.reset_counters=counters
        self.t.xyz=tuple(a+b for a,b in zip(self.raw,self.offset))
        self.t.yaw=self.raw_yaw
        self.t.valid=position_ready(msg, self.attitude_aligned, self.reset_detected)
        self.t.received=time.monotonic()

    def clear_estimator_latch(self):
        """Called only by Supervisor.reset(), which requires landed and disarmed."""
        self.reset_detected=False

    def estimator(self,msg):
        self.attitude_aligned=bool(msg.cs_tilt_align and msg.cs_yaw_align)
        self.external_position_fused=bool(msg.cs_ev_pos)
        self.external_height_fused=bool(msg.cs_ev_hgt)
        if not self.attitude_aligned:
            self.t.valid=False

    def status(self,msg):
        self.t.armed=msg.arming_state==VehicleStatus.ARMING_STATE_ARMED
        self.t.offboard=msg.nav_state==VehicleStatus.NAVIGATION_STATE_OFFBOARD

    def land_state(self,msg): self.t.landed=msg.landed
    def battery(self,msg): self.t.battery=msg.remaining if msg.connected else -1.
    def ack(self,msg): self.last_ack=(msg.command,msg.result,time.monotonic())

    def vision(self,msg):
        data=json.loads(msg.data)
        with self.lock:
            now=time.monotonic()
            if data.get("age",10)>0.3: return
            # Map axes must agree with the simulator ENU axes. Yaw discrepancy rejects alignment.
            if abs(math.atan2(math.sin(data["yaw"]-self.raw_yaw),math.cos(data["yaw"]-self.raw_yaw)))>0.35:
                return
            if not self.map_aligned and self.active:
                delta=tuple(a-b for a,b in zip(data["position"],self.raw))
                # Only accept near-zero startup origin correction; never jump a live setpoint.
                if math.sqrt(sum(v*v for v in delta))>0.15: return
                self.map_aligned=True
            self.pose_map=data["position"]
            self.map_valid_until=now+0.5
            for marker in data["markers"]:
                self.markers[marker["id"]]=(marker,now)

    def telemetry(self):
        with self.lock:
            result=Telemetry(**vars(self.t))
            now=time.monotonic()
            for name in ("vehicle_local_position","vehicle_status","vehicle_land_detected","battery_status","estimator_status_flags"):
                if now-self.fresh.get(name,-math.inf)>1.0:
                    result.received=-math.inf
            return result

    def diagnostics(self):
        """Report actual reception state without changing preflight decisions.

        ROS graph queries (count_publishers) can stall while DDS discovery is busy. They
        run outside the backend lock and are cached for 2 s, so a status request can never
        hold up the setpoint timer or the supervisor (whose 0.5 s liveness check would
        otherwise land the aircraft although nothing is wrong).
        """
        names = ((VehicleLocalPosition, "vehicle_local_position"),
                 (VehicleStatus, "vehicle_status"),
                 (VehicleLandDetected, "vehicle_land_detected"),
                 (BatteryStatus, "battery_status"),
                 (EstimatorStatusFlags, "estimator_status_flags"))
        with self.lock:
            now = time.monotonic()
            snapshot = {name: (topic("out", name, cls), self.fresh.get(name), self.stamps.get(name))
                        for cls, name in names}
            result = dict(executor_alive=self.thread.is_alive(),
                          attitude_aligned=self.attitude_aligned,
                          external_position_fused=self.external_position_fused,
                          external_height_fused=self.external_height_fused,
                          map_observation_fresh=now <= self.map_valid_until,
                          reset_counters=self.reset_counters)
        cache = getattr(self, "_publisher_cache", None)
        if cache is None or now - cache[0] > 2.0:
            cache = (now, {name: self.node.count_publishers(path) for name, (path, _, _) in snapshot.items()})
            self._publisher_cache = cache
        result["channels"] = {name: dict(topic=path, age=None if received is None else now-received,
                                         timestamp=stamp, publishers=cache[1][name])
                              for name, (path, received, stamp) in snapshot.items()}
        return result

    def timestamp(self): return self.node.get_clock().now().nanoseconds//1000

    def command(self,command,**params):
        msg=VehicleCommand(timestamp=self.timestamp(),command=command,target_system=1,target_component=1,
                           source_system=1,source_component=191,from_external=True)
        for name,value in params.items(): setattr(msg,name,float(value))
        self.pub_command.publish(msg)

    def begin(self,xyz,yaw):
        with self.lock:
            self.target=xyz;self.yaw=yaw;self.start=time.monotonic()
            self.active=True;self.engaged=False;self.landing=False;self.last_request=0.

    def setpoint(self,xyz,yaw):
        with self.lock: self.target=xyz;self.yaw=yaw

    def relinquish(self):
        with self.lock: self.active=False;self.landing=False

    def land(self):
        with self.lock:
            self.active=False
            self.landing=True

    def pump(self):
        with self.lock:
            now=time.monotonic()
            if self.active and now-self.last_supervisor_tick>0.5:
                self.active=False
                self.landing=True
            if self.landing:
                if self.t.armed and now-self.last_request>1:
                    self.command(VehicleCommand.VEHICLE_CMD_NAV_LAND)
                    self.last_request=now
                return
            if not self.active:return
            if self.t.armed and self.t.offboard:self.engaged=True
            if self.engaged and not self.t.offboard:
                self.active=False
                return
            mode=OffboardControlMode(timestamp=self.timestamp(),position=True)
            self.pub_mode.publish(mode)
            x,y,z=self.target
            msg=TrajectorySetpoint(timestamp=self.timestamp(),position=[float(y),float(x),float(-z)],
                velocity=[math.nan]*3,acceleration=[math.nan]*3,jerk=[math.nan]*3,
                yaw=float(math.pi/2-self.yaw),yawspeed=math.nan)
            self.pub_target.publish(msg)
            if now-self.start>1.2 and now-self.last_request>1 and not (self.t.armed and self.t.offboard):
                self.command(VehicleCommand.VEHICLE_CMD_DO_SET_MODE,param1=1,param2=6)
                if not self.t.armed:
                    self.command(VehicleCommand.VEHICLE_CMD_COMPONENT_ARM_DISARM,param1=1)
                self.last_request=now

    def tick(self):
        with self.lock: self.last_supervisor_tick=time.monotonic()

    def marker(self,marker_id):
        with self.lock:
            observation=self.markers.get(marker_id)
            if not observation or time.monotonic()-observation[1]>0.5:
                raise FlightError("MARKER_NOT_FOUND","No fresh mapped observation")
            marker,stamp=observation
            return dict(id=marker_id,x=marker["x"],y=marker["y"],z=0.,age=time.monotonic()-stamp,
                        frame_id="map",source="camera_aruco")

    def led(self,color):
        self.pub_led.publish(String(data=color))
