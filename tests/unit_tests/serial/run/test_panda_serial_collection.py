from unittest.mock import MagicMock, call, patch

from bluesky.run_engine import RunEngine

from i19_bluesky.parameters.devices_composites import SerialCollectionEh2PandaComposite
from i19_bluesky.parameters.serial_parameters import SerialExperimentEh2
from i19_bluesky.serial.run.trigger_serial_collection import (
    trigger_serial_collection,
)


@patch("i19_bluesky.serial.run.trigger_serial_collection.bps.complete")
@patch("i19_bluesky.serial.run.trigger_serial_collection.bps.kickoff")
async def test_trigger_collection_on_single_well(
    mock_kickoff: MagicMock,
    mock_complete: MagicMock,
    devices: SerialCollectionEh2PandaComposite,
    RE: RunEngine,
):
    wells_to_collect = {"02": (1, 0, 2)}

    RE(
        trigger_serial_collection(
            0.0, 90.0, wells_to_collect, devices.eiger, devices.serial_stages
        )
    )

    assert await devices.serial_stages.phi.user_readback.get_value() == 90.0
    assert await devices.serial_stages.x.user_readback.get_value() == 1.0
    assert await devices.serial_stages.z.user_readback.get_value() == 2.0


@patch("i19_bluesky.serial.run.trigger_serial_collection.bps.complete")
@patch("i19_bluesky.serial.run.trigger_serial_collection.bps.kickoff")
@patch("i19_bluesky.serial.run.trigger_serial_collection.bps.abs_set")
@patch("i19_bluesky.serial.run.trigger_serial_collection.move_stage_x_and_z")
def test_trigger_serial_call_order(
    mock_move_stage_x_and_z: MagicMock,
    mock_set_value_for_params: MagicMock,
    mock_kickoff: MagicMock,
    mock_complete: MagicMock,
    parameters: SerialExperimentEh2,
    devices: SerialCollectionEh2PandaComposite,
    RE: RunEngine,
):
    wells_to_collect = {"01": (0, 0, 0), "10": (1, 0, 0)}
    parameters.rot_axis_start = 5.0
    parent_mock = MagicMock()
    parent_mock.attach_mock(mock_set_value_for_params, "mock_set_value_for_params")
    parent_mock.attach_mock(mock_move_stage_x_and_z, "mock_move_stage_x_and_z")
    parent_mock.attach_mock(mock_kickoff, "mock_kickoff")
    parent_mock.attach_mock(mock_complete, "mock_complete")
    RE(
        trigger_serial_collection(
            parameters.panda_rotation_params.scan_start_deg,
            parameters.panda_rotation_params.scan_end_deg,
            wells_to_collect,
            devices.eiger,
            devices.serial_stages,
        )
    )
    expected_calls = [
        call.mock_kickoff(devices.eiger, wait=True),
        call.mock_move_stage_x_and_z(0, 0, devices.serial_stages),
        call.mock_move_stage_x_and_z(1, 0, devices.serial_stages),
        call.mock_set_value_for_params(devices.serial_stages.phi, 6.0, wait=True),
        call.mock_set_value_for_params(devices.serial_stages.phi, 5.0, wait=True),
        call.mock_complete(devices.eiger, wait=True),
    ]
    parent_mock.assert_has_calls(expected_calls, any_order=True)
