"""SITL hover calibration is derived from model physics, never hand-tuned limits."""
import math
from pathlib import Path
import pytest
from tools.sitl_hover_thrust import compute, hover_command

ROOT = Path(__file__).resolve().parents[1]


def write(root, name, body):
    path = root / name / "model.sdf"
    path.parent.mkdir(parents=True)
    path.write_text("<?xml version='1.0'?><sdf version='1.9'><model name='%s'>%s</model></sdf>" % (name, body))


def motor(index):
    return ("<plugin filename='gz-sim-multicopter-motor-model-system' name='gz::sim::systems::MulticopterMotorModel'>"
            "<maxRotVelocity>1000.0</maxRotVelocity><motorConstant>8.54858e-06</motorConstant>"
            "<motorNumber>%d</motorNumber></plugin>" % index)


@pytest.fixture
def models(tmp_path):
    write(tmp_path, "x500_base", "<link name='base_link'><inertial><mass>2.0</mass></inertial></link>" +
          "".join("<link name='rotor_%d'><inertial><mass>0.016076923076923075</mass></inertial></link>" % i
                  for i in range(4)))
    write(tmp_path, "x500", "<include merge='true'><uri>model://x500_base</uri></include>" +
          "".join(motor(i) for i in range(4)))
    # Upstream sensor models use undeclared gz: prefixes on attributes.
    write(tmp_path, "optical_flow", "<link name='flow_link'><inertial><mass>0.050</mass></inertial>"
          "<sensor name='optical_flow' type='custom' gz:type='optical_flow'/></link>")
    write(tmp_path, "LW20", "<link name='lw20_link'><inertial><mass>0.02</mass></inertial></link>")
    write(tmp_path, "x500_flow", "<include merge='true'><uri>x500</uri></include>"
          "<include merge='true'><uri>model://optical_flow</uri></include>"
          "<include merge='true'><uri>model://LW20</uri></include>"
          "<link name='lidar_sensor_link'><inertial><mass>0.001</mass></inertial></link>"
          "<link name='zymyr_camera'><inertial><mass>0.01</mass></inertial></link>")
    airframe = tmp_path / "4001_gz_x500"
    airframe.write_text("param set-default MPC_THR_HOVER 0.60\nparam set-default SIM_GZ_EC_MIN1 150\n"
                        "param set-default SIM_GZ_EC_MAX1 1000\n")
    world = tmp_path / "cage.sdf"
    world.write_text("<sdf version='1.9'><world name='w'><gravity>0 0 -9.8</gravity></world></sdf>")
    return tmp_path, airframe, world


def test_pinned_x500_flow_with_camera(models):
    root, airframe, world = models
    result = compute(root, "x500_flow", airframe, world)
    assert result["motors"] == 4
    assert result["mass_kg"] == pytest.approx(2.145308, abs=1e-6)
    # Balances weight with four k*omega^2 rotors through the linear 150..1000 rad/s mapping.
    omega = (result["mpc_thr_hover"] * 850 + 150)
    assert 4 * 8.54858e-06 * omega ** 2 == pytest.approx(2.145308 * 9.8, rel=0.005)
    assert result["mpc_thr_hover"] == pytest.approx(0.746, abs=0.001)
    # The generic airframe default would not lift this vehicle.
    assert 4 * 8.54858e-06 * (0.60 * 850 + 150) ** 2 < 0.75 * 2.145308 * 9.8  # ~71 % of weight


def test_stock_x500_matches_reference_physics(models):
    root, airframe, world = models
    assert compute(root, "x500", airframe, world)["mpc_thr_hover"] == pytest.approx(0.728, abs=0.001)


@pytest.mark.parametrize("mass", [0.2, 5.0])
def test_implausible_vehicle_is_rejected(mass):
    with pytest.raises(ValueError):
        hover_command(mass, 8.54858e-06, 4, 150, 1000, 9.8)


def test_invalid_inputs_are_rejected():
    for args in [(2.0, 0, 4, 150, 1000, 9.8), (2.0, 8.5e-6, 0, 150, 1000, 9.8), (2.0, 8.5e-6, 4, 1000, 150, 9.8)]:
        with pytest.raises(ValueError):
            hover_command(*args)


def test_sitl_entrypoint_uses_derived_value_only_in_simulation():
    entrypoint = (ROOT / "sim/container/entrypoint.sh").read_text()
    assert "tools/sitl_hover_thrust.py" in entrypoint
    assert 'PX4_PARAM_MPC_THR_HOVER="$hover_thrust"' in entrypoint
    assert "PX4_PARAM_MPC_USE_HTE=0" in entrypoint
    # Flight limits stay as they were.
    assert "PX4_PARAM_MPC_XY_VEL_MAX=0.5 PX4_PARAM_MPC_Z_VEL_MAX_UP=0.5 PX4_PARAM_MPC_Z_VEL_MAX_DN=0.4" in entrypoint
    assert "sitl_hover_thrust.py" in (ROOT / "sim/Dockerfile").read_text()


def test_body_offset_follows_merged_model_pose(models):
    root, airframe, world = models
    # Upstream x500_base places its links 0.24 m above the model origin.
    text = (root / "x500_base" / "model.sdf").read_text()
    (root / "x500_base" / "model.sdf").write_text(text.replace("<model name='x500_base'>", "<model name='x500_base'><pose>0 0 .24 0 0 0</pose>"))
    assert compute(root, "x500_flow", airframe, world)["body_above_model_origin_m"] == pytest.approx(.24)
