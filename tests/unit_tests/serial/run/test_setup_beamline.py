from unittest.mock import MagicMock, patch

from bluesky.run_engine import RunEngine

from i19_bluesky.parameters.devices_composites import SerialCollectionEh2PandaComposite
from i19_bluesky.parameters.serial_parameters import SerialExperimentEh2
from i19_bluesky.serial.device_setup_plans.diffractometer_plans import DEAD_TIME_S
from i19_bluesky.serial.run.setup_for_collection import (
    beamline_setup_tasks,
)


@patch("i19_bluesky.serial.run.setup_for_collection.setup_panda_for_rotation")
@patch("i19_bluesky.serial.run.setup_for_collection.setup_beamline_for_collection")
@patch("i19_bluesky.serial.run.setup_for_collection.open_experiment_shutter")
async def test_beamline_setup_tasks(
    mock_open_shutter: MagicMock,
    mock_beamline_setup: MagicMock,
    mock_panda_setup: MagicMock,
    parameters: SerialExperimentEh2,
    devices: SerialCollectionEh2PandaComposite,
    RE: RunEngine,
):
    expected_phi_velocity = parameters.rot_axis_increment / (
        parameters.exposure_time_s + DEAD_TIME_S
    )

    RE(beamline_setup_tasks(parameters, devices))

    mock_open_shutter.assert_called_once_with(devices.shutter)
    mock_beamline_setup.assert_called_once_with(
        "100um",
        devices.backlight,
        devices.beamstop,
        devices.pinhole_and_collimator,
    )
    mock_panda_setup.assert_called_once_with(
        parameters.panda_rotation_params, devices.panda, devices.serial_stages
    )

    assert await devices.serial_stages.phi.velocity.get_value() == expected_phi_velocity

    assert (
        await devices.serial_stages.phi.user_readback.get_value()
        == parameters.rot_axis_start
    )

    assert (
        await devices.diffractometer.det_stage.det_z.user_readback.get_value()
        == parameters.detector_distance_mm
    )
    assert (
        await devices.diffractometer.det_stage.two_theta.user_readback.get_value()
        == parameters.two_theta_deg
    )
