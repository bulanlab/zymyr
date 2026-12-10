"""Physical hover thrust command for the SITL vehicle, derived from its model files.

PX4's gz x500 airframe default MPC_THR_HOVER=0.60 is a generic starting value.
The x500_flow model used here (frame, rotors, optical flow, rangefinder and the
ZYMYR camera) needs a larger normalised command to carry its weight. While the
vehicle is still on the ground the hover-thrust estimator learns from zero
acceleration and pulls the estimate further down, so at the slow real-time
factor of CPU-only CI the takeoff ramp never reaches lift-off within the
unchanged mission deadline.

This computes the command at which the simulated rotors balance gravity:

    omega = sqrt(m * g / (n * k))      Gazebo MulticopterMotorModel thrust k*omega^2
    u     = (omega - min) / (max - min) PX4 gz_bridge linear ESC mapping SIM_GZ_EC_MIN/MAX

It is a SITL-only model calibration. It never changes geofence, speed, height,
battery, freshness, deadline or arming limits.
"""
import argparse
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET


def _parse(path):
    """Parse SDF that may use undeclared prefixes such as <gz:...>."""
    text = Path(path).read_text()
    text = re.sub(r"<(/?)([A-Za-z_][\w.-]*):", r"<\1\2_", text)
    text = re.sub(r"(\s)([A-Za-z_][\w.-]*):([A-Za-z_][\w.-]*=)", r"\1\2_\3", text)
    return ET.fromstring(text)


def model_mass(models_root, name, seen=None):
    """Total link mass of a Gazebo model, following merged includes."""
    seen = set() if seen is None else seen
    if name in seen:
        raise ValueError("Recursive model include: " + name)
    seen = seen | {name}
    root = _parse(Path(models_root) / name / "model.sdf")
    model = root.find("model")
    if model is None:
        raise ValueError("No model element in " + name)
    mass = 0.0
    for link in model.findall("link"):
        value = link.findtext("inertial/mass")
        if value is not None:
            mass += float(value)
    for include in model.findall("include"):
        uri = (include.findtext("uri") or "").strip()
        mass += model_mass(models_root, uri.removeprefix("model://"), seen)
    return mass


def motors(models_root, name, seen=None):
    """(count, motor_constant) of MulticopterMotorModel plugins in the model tree."""
    seen = set() if seen is None else seen
    seen = seen | {name}
    model = _parse(Path(models_root) / name / "model.sdf").find("model")
    found = []
    for plugin in model.findall("plugin"):
        constant = plugin.findtext("motorConstant")
        if constant is not None:
            found.append(float(constant))
    for include in model.findall("include"):
        uri = (include.findtext("uri") or "").strip().removeprefix("model://")
        if uri not in seen:
            found.extend(motors(models_root, uri, seen)[2])
    if not found:
        return 0, 0.0, found
    if max(found) - min(found) > 1e-12:
        raise ValueError("Motors with different constants are not supported")
    return len(found), found[0], found


def body_offset(models_root, name, seen=None):
    """Height of base_link above the model origin that Gazebo pose observers report.

    Merged includes place the included model's own <pose> between the outer
    model origin and its links; base_link has no pose of its own in x500_base.
    """
    seen = set() if seen is None else seen
    seen = seen | {name}
    model = _parse(Path(models_root) / name / "model.sdf").find("model")
    link = model.find("link[@name='base_link']")
    if link is not None:
        own = model.findtext("pose")
        link_pose = link.findtext("pose")
        z = float(own.split()[2]) if own and own.strip() else 0.0
        if link_pose and link_pose.strip() and link.find("pose").get("relative_to") in (None, "__model__"):
            z += float(link_pose.split()[2])
        return z
    for include in model.findall("include"):
        uri = (include.findtext("uri") or "").strip().removeprefix("model://")
        if uri in seen:
            continue
        found = body_offset(models_root, uri, seen)
        if found is not None:
            pose = include.findtext("pose")
            return found + (float(pose.split()[2]) if pose and pose.strip() else 0.0)
    return None


def esc_range(airframe):
    """SIM_GZ_EC_MIN1/MAX1 from the PX4 airframe script."""
    text = Path(airframe).read_text()
    values = {}
    for key in ("MIN", "MAX"):
        match = re.search(r"param set-default SIM_GZ_EC_%s1\s+([0-9.]+)" % key, text)
        if not match:
            raise ValueError("SIM_GZ_EC_%s1 not found in airframe" % key)
        values[key] = float(match.group(1))
    return values["MIN"], values["MAX"]


def gravity(world):
    if world is None:
        return 9.8
    text = _parse(world).findtext("world/gravity")
    if not text:
        return 9.8
    return abs(float(text.split()[2]))


def hover_command(mass, motor_constant, motor_count, esc_min, esc_max, g):
    if not (mass > 0 and motor_constant > 0 and motor_count > 0 and esc_max > esc_min >= 0 and g > 0):
        raise ValueError("Invalid physical inputs")
    omega = math.sqrt(mass * g / (motor_count * motor_constant))
    command = (omega - esc_min) / (esc_max - esc_min)
    if not 0.2 <= command <= 0.9:
        # Outside this band the vehicle would be under-powered or implausible.
        raise ValueError("Implausible hover command %.3f" % command)
    return command, omega


def compute(models_root, model, airframe, world=None):
    mass = model_mass(models_root, model)
    count, constant, _ = motors(models_root, model)
    esc_min, esc_max = esc_range(airframe)
    g = gravity(world)
    command, omega = hover_command(mass, constant, count, esc_min, esc_max, g)
    offset = body_offset(models_root, model)
    if offset is None or not 0 <= offset <= 1:
        raise ValueError("Cannot determine base_link height above the model origin")
    return dict(model=model, mass_kg=round(mass, 6), body_above_model_origin_m=round(offset, 4), gravity=g, motors=count, motor_constant=constant,
                esc_min=esc_min, esc_max=esc_max, hover_rad_s=round(omega, 2),
                mpc_thr_hover=round(command, 3), scope="SITL model calibration only")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--models", required=True)
    parser.add_argument("--model", default="x500_flow")
    parser.add_argument("--airframe", required=True)
    parser.add_argument("--world")
    parser.add_argument("--report")
    args = parser.parse_args(argv)
    result = compute(args.models, args.model, args.airframe, args.world)
    if args.report:
        Path(args.report).write_text(json.dumps(result, indent=2) + "\n")
    print("%.3f" % result["mpc_thr_hover"])


if __name__ == "__main__":
    main()
