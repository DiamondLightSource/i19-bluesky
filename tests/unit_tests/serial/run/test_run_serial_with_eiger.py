from unittest.mock import MagicMock, patch

from bluesky import RunEngine

from i19_bluesky.parameters.devices_composites import SerialCollectionEh2PandaComposite
from i19_bluesky.parameters.serial_parameters import SerialExperimentEh2
from i19_bluesky.serial.run.run_serial_with_eiger import run_eiger_collection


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
