from unittest.mock import MagicMock, patch

from bluesky import RunEngine

from i19_bluesky.parameters.devices_composites import SerialCollectionEh2PandaComposite
from i19_bluesky.parameters.serial_parameters import SerialExperimentEh2
from i19_bluesky.serial.run.run_serial_with_eiger import (
    clean_up_at_end,
    on_abort_plan,
    run_eiger_collection,
)


@patch("i19_bluesky.serial.run.run_serial_with_eiger.clean_up_at_end")
@patch("i19_bluesky.serial.run.run_serial_with_eiger.main_collection_plan")
def test_run_eiger_collection(
    mock_main_plan: MagicMock,
    mock_clean_up_plan: MagicMock,
    parameters: SerialExperimentEh2,
    devices: SerialCollectionEh2PandaComposite,
    RE: RunEngine,
):
    RE(run_eiger_collection(parameters, devices))

    mock_main_plan.assert_called_once_with(parameters, devices)
    mock_clean_up_plan.assert_called_once_with(
        parameters.rot_axis_start, devices.panda, devices.serial_stages, devices.shutter
    )


@patch("i19_bluesky.serial.run.run_serial_with_eiger.LOGGER")
@patch("i19_bluesky.serial.run.run_serial_with_eiger.bps.abs_set")
def test_on_abort_plan(
    mock_set: MagicMock,
    mock_logger: MagicMock,
    devices: SerialCollectionEh2PandaComposite,
    RE: RunEngine,
):
    RE(on_abort_plan(devices.serial_stages, Exception("Something went very wrong")))

    mock_set.assert_called_once_with(devices.serial_stages.phi.motor_stop, 1, wait=True)


@patch("i19_bluesky.serial.run.run_serial_with_eiger.reset_panda")
@patch("i19_bluesky.serial.run.run_serial_with_eiger.close_experiment_shutter")
async def test_clean_up_at_end(
    mock_close_shutter: MagicMock,
    mock_reset_panda: MagicMock,
    devices: SerialCollectionEh2PandaComposite,
    RE: RunEngine,
):
    RE(clean_up_at_end(1.0, devices.panda, devices.serial_stages, devices.shutter))

    mock_reset_panda.assert_called_once()
    mock_close_shutter.assert_called_once()
    assert await devices.serial_stages.phi.user_readback.get_value() == 1.0
