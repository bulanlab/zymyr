"""Create a local cage world and add a downward camera to upstream x500_flow."""
import argparse
import copy
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import cv2
from zymyr.vision import generate_marker


def add_box(world,name,xyz,size,color,collision=False):
    model=ET.SubElement(world,"model",name=name)
    ET.SubElement(model,"static").text="true"
    ET.SubElement(model,"pose").text=" ".join(map(str,xyz))+" 0 0 0"
    link=ET.SubElement(model,"link",name="link")
    for kind in (["visual","collision"] if collision else ["visual"]):
        item=ET.SubElement(link,kind,name=kind)
        geometry=ET.SubElement(item,"geometry")
        ET.SubElement(ET.SubElement(geometry,"box"),"size").text=" ".join(map(str,size))
        if kind=="visual":
            ET.SubElement(item,"cast_shadows").text="false"
            material=ET.SubElement(item,"material")
            ET.SubElement(material,"ambient").text=color
            ET.SubElement(material,"diffuse").text=color
    return model


def batch_floor_visuals(world, output):
    """Batch decorative boxes by material without changing their geometry.

    These boxes have never had collisions. Keep all six faces and their original
    coordinates, but avoid hundreds of scene entities and separate draw calls.
    """
    groups = {}
    for model in list(world.findall("model")):
        if not model.get("name", "").startswith(("texture_", "tag_")):
            continue
        visual = model.find("link/visual")
        xyz = [float(v) for v in model.findtext("pose").split()[:3]]
        size = [float(v) for v in visual.findtext("geometry/box/size").split()]
        color = visual.findtext("material/diffuse")
        groups.setdefault(color, []).append((xyz, size))
        world.remove(model)
    mesh_dir = output / "meshes"
    mesh_dir.mkdir(exist_ok=True)
    model = ET.SubElement(world, "model", name="floor_markings")
    ET.SubElement(model, "static").text = "true"
    link = ET.SubElement(model, "link", name="link")
    # Counter-clockwise outward faces, independent vertices for flat normals.
    faces = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
    normals = ((0, 0, -1), (0, 0, 1), (0, -1, 0),
               (1, 0, 0), (0, 1, 0), (-1, 0, 0))
    for index, (color, boxes) in enumerate(groups.items()):
        lines = ["# ZYMYR floor boxes in world coordinates",
                 f"mtllib floor_{index}.mtl", "o floor_markings", "usemtl floor"]
        lines.extend("vn " + " ".join(map(str, n)) for n in normals)
        vertex = 1
        for (x, y, z), (sx, sy, sz) in boxes:
            corners = [(x+dx*sx/2, y+dy*sy/2, z+dz*sz/2)
                       for dx, dy, dz in ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                                          (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))]
            lines.extend("v " + " ".join(format(v, ".12g") for v in c) for c in corners)
            for normal, face in enumerate(faces, 1):
                for triangle in ((face[0], face[1], face[2]), (face[0], face[2], face[3])):
                    lines.append("f " + " ".join(f"{vertex+k}//{normal}" for k in triangle))
            vertex += 8
        path = mesh_dir / f"floor_{index}.obj"
        path.write_text("\n".join(lines) + "\n")
        rgb = " ".join(color.split()[:3])
        path.with_suffix(".mtl").write_text(f"newmtl floor\nKa {rgb}\nKd {rgb}\nKs 0 0 0\nd 1\nillum 1\n")
        visual = ET.SubElement(link, "visual", name=f"material_{index}")
        mesh = ET.SubElement(ET.SubElement(visual, "geometry"), "mesh")
        ET.SubElement(mesh, "uri").text = path.resolve().as_uri()
        ET.SubElement(visual, "cast_shadows").text = "false"
        material = ET.SubElement(visual, "material")
        ET.SubElement(material, "ambient").text = color
        ET.SubElement(material, "diffuse").text = color


def generate(source,output,map_file):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    tree=ET.parse(Path(source)/"worlds/default.sdf")
    world=tree.getroot().find("world");world.set("name","zymyr_cage")
    # CPU-only acceptance retains camera geometry/rates but omits shadow maps.
    # Per-visual cast_shadows=false alone still leaves the global shadow pass
    # active for the upstream vehicle and sunlight.
    scene = world.find("scene")
    if scene is None:
        scene = ET.SubElement(world, "scene")
    shadows = scene.find("shadows")
    if shadows is None:
        shadows = ET.SubElement(scene, "shadows")
    shadows.text = "false"
    for light in world.findall("light"):
        cast = light.find("cast_shadows")
        if cast is None:
            cast = ET.SubElement(light, "cast_shadows")
        cast.text = "false"

    # Explicit world plugins override Gazebo's default server plugin list.
    # Preserve the pinned PX4 sensor and optical-flow systems, including settings.
    plugins=ET.parse(Path(source)/"server.config").findall("./plugins/plugin")
    if not plugins:
        raise ValueError("PX4 server.config contains no plugins")
    for original in plugins:
        # The optional H.264 streamer is unused by the ROS camera pipeline.
        # Avoid encoding every optical-flow frame on CPU-only CI runners.
        if original.get("name") == "custom::GstCameraSystem":
            continue
        if original.get("entity_type") != "world":
            continue
        plugin=copy.deepcopy(original)
        plugin.attrib.pop("entity_type",None)
        plugin.attrib.pop("entity_name",None)
        existing=world.find("plugin[@name='"+plugin.get("name","")+"']")
        if existing is None:
            world.append(plugin)
    for name,xyz,size in [("west",(-2.1,0,1.2),(.05,4.2,2.4)),("east",(2.1,0,1.2),(.05,4.2,2.4)),
                         ("north",(0,2.1,1.2),(4.2,.05,2.4)),("south",(0,-2.1,1.2),(4.2,.05,2.4)),
                         ("roof",(0,0,2.4),(4.2,4.2,.05))]:
        add_box(world,name,xyz,size,"0.3 0.4 0.5 0.2",True)
    # Small deterministic texture patches help optical flow away from the tags.
    for i in range(-9,10):
        for j in range(-9,10):
            if (i*7+j*11)%5==0:add_box(world,f"texture_{i}_{j}",(i*.2,j*.2,.001),(.04,.06,.002),"0.3 0.3 0.3 1")
    dictionary=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    markers=json.loads(Path(map_file).read_text())["markers"]
    for marker in markers:
        if marker.get("yaw",0)!=0:raise ValueError("Generator currently supports yaw=0 floor tags")
        x,y,size=marker["x"],marker["y"],marker["size"]
        add_box(world,f"tag_{marker['id']}_white",(x,y,.004),(size*1.3,size*1.3,.004),"1 1 1 1")
        pixels=generate_marker(dictionary,marker["id"],6)
        for row in range(6):
            for col in range(6):
                if pixels[row,col]==0:
                    add_box(world,f"tag_{marker['id']}_{row}_{col}",
                            (x+(col-2.5)*size/6,y+(2.5-row)*size/6,.007),
                            (size/6,size/6,.002),"0 0 0 1")
    batch_floor_visuals(world, output)
    ET.indent(tree);tree.write(output/"cage.sdf",encoding="utf-8",xml_declaration=True)
    model_path=Path(source)/"models/x500_flow/model.sdf"
    tree=ET.parse(model_path);model=tree.getroot().find("model")
    # SceneBroadcaster poses lack per-pose frame headers, so ros_gz cannot
    # preserve their model identity in TFMessage. PosePublisher supplies them.
    pose_name = "gz::sim::systems::PosePublisher"
    if model.find("plugin[@name='"+pose_name+"']") is None:
        pose = ET.SubElement(model, "plugin", name=pose_name,
                             filename="gz-sim-pose-publisher-system")
        for key, value in dict(publish_model_pose="true", publish_link_pose="false",
                               publish_nested_model_pose="false",
                               use_pose_vector_msg="true", update_frequency="60").items():
            ET.SubElement(pose, key).text = value
    # Mount the down camera on an existing link. Adding a new fixed-joint link
    # changes the vehicle dynamics graph and can pin the model in DART.
    host = model.find("link[@name='lidar_sensor_link']")
    if host is None:
        host = model.find("link[@name='base_link']")
    if host is None:
        raise ValueError("x500_flow lacks a camera mounting link")
    if host.find("sensor[@name='down']") is None:
        camera = ET.fromstring('''<sensor name="down" type="camera"><pose relative_to="base_link">0 0 -0.10 0 1.5707963267948966 0</pose><always_on>true</always_on><update_rate>30</update_rate><topic>/zymyr/down/image</topic><camera><horizontal_fov>1.6</horizontal_fov><image><width>640</width><height>480</height><format>R8G8B8</format></image><clip><near>0.02</near><far>20</far></clip><camera_info_topic>/zymyr/down/camera_info</camera_info_topic></camera></sensor>''')
        host.append(camera)
    old_camera = model.find("link[@name='zymyr_camera']")
    if old_camera is not None:
        model.remove(old_camera)
    old_joint = model.find("joint[@name='zymyr_camera_joint']")
    if old_joint is not None:
        model.remove(old_joint)
    ET.indent(tree);tree.write(model_path,encoding="utf-8",xml_declaration=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--source",required=True);p.add_argument("--output",required=True);p.add_argument("--map",required=True)
    args=p.parse_args();generate(args.source,args.output,args.map)
