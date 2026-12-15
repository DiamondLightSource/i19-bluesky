from pathlib import Path
from unittest.mock import MagicMock, call, patch

from bluesky import RunEngine
from dodal.devices.beamlines.i19.pin_col_stages import (
    PinColRequest,
)
from ophyd_async.core import DetectorTrigger, TriggerInfo, set_mock_value

from i19_bluesky.parameters.components import DetectorType
from i19_bluesky.parameters.devices_composites import SerialCollectionEh2PandaComposite
from i19_bluesky.parameters.serial_parameters import SerialExperimentEh2
from i19_bluesky.serial.run.run_serial_with_eiger import (
    clean_up_at_end,
    main_collection_plan,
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


@patch("i19_bluesky.serial.run.run_serial_with_eiger.beamline_setup_tasks")
@patch("i19_bluesky.serial.run.run_serial_with_eiger.set_eiger_params")
@patch(
    "i19_bluesky.serial.run.run_serial_with_eiger.set_collection_directory_and_filename"
)
@patch("i19_bluesky.serial.run.run_serial_with_eiger.bps.prepare")
@patch("i19_bluesky.serial.run.run_serial_with_eiger.trigger_serial_collection")
def test_main_collection_plan_single_arm(
    mock_collect: MagicMock,
    mock_prepare: MagicMock,
    mock_set_path: MagicMock,
    mock_set_eiger_params: MagicMock,
    mock_beamline_setup: MagicMock,
    devices: SerialCollectionEh2PandaComposite,
    RE: RunEngine,
):
    parameters = SerialExperimentEh2(
        visit=Path("/tmp/i19-2/cm12345-1"),
        dataset="foo",
        filename_prefix="bar_01",
        images_per_well=10,
        exposure_time_s=0.1,
        detector_distance_mm=320,
        two_theta_deg=0,
        transmission_fraction=0.3,
        aperture_request=PinColRequest.PCOL100,
        detector_type=DetectorType.EIGER,
        wells_to_collect={"01": (0, 0, 0), "03": (0.5, 0, 1.0)},
        wells_series_len=2,
        rot_axis_start=0,
        rot_axis_increment=0.1,
    )
    set_mock_value(devices.energy_device.energy_in_kev, 17.9)
    set_mock_value(devices.energy_device.wavelength_in_a, 0.649)

    expected_trigger_info = TriggerInfo(
        collections_per_event=20,
        number_of_events=1,
        trigger=DetectorTrigger.EXTERNAL_EDGE,
        livetime=parameters.exposure_time_s,
    )

    RE(main_collection_plan(parameters, devices))

    # Common calls just made once
    assert mock_beamline_setup.call_count == 1
    mock_set_eiger_params.assert_called_once_with(
        parameters, 17.9, 0.649, devices.eiger
    )

    # These depend on how many times the detector should be armed
    mock_set_path.assert_called_once_with(
        parameters.visit, parameters.dataset, f"{parameters.filename_prefix}_01"
    )
    mock_prepare.assert_called_once_with(
        devices.eiger, expected_trigger_info, wait=True
    )
    assert mock_collect.call_count == 1


@patch("i19_bluesky.serial.run.run_serial_with_eiger.beamline_setup_tasks")
@patch("i19_bluesky.serial.run.run_serial_with_eiger.set_eiger_params")
@patch(
    "i19_bluesky.serial.run.run_serial_with_eiger.set_collection_directory_and_filename"
)
@patch("i19_bluesky.serial.run.run_serial_with_eiger.bps.prepare")
@patch("i19_bluesky.serial.run.run_serial_with_eiger.trigger_serial_collection")
def test_main_collection_plan_multi_arm(
    mock_collect: MagicMock,
    mock_prepare: MagicMock,
    mock_set_path: MagicMock,
    mock_set_eiger_params: MagicMock,
    mock_beamline_setup: MagicMock,
    devices: SerialCollectionEh2PandaComposite,
    RE: RunEngine,
):
    parameters = SerialExperimentEh2(
        visit=Path("/tmp/i19-2/cm12345-1"),
        dataset="foo",
        filename_prefix="bar_01",
        images_per_well=10,
        exposure_time_s=0.1,
        detector_distance_mm=320,
        two_theta_deg=0,
        transmission_fraction=0.3,
        aperture_request=PinColRequest.PCOL100,
        detector_type=DetectorType.EIGER,
        wells_to_collect={"01": (0, 0, 0), "02": (0.5, 0, 0.5), "03": (0.5, 0, 1.0)},
        wells_series_len=2,
        rot_axis_start=0,
        rot_axis_increment=0.1,
    )

    set_mock_value(devices.energy_device.energy_in_kev, 17.9)
    set_mock_value(devices.energy_device.wavelength_in_a, 0.649)

    RE(main_collection_plan(parameters, devices))

    # Common calls just made once
    assert mock_beamline_setup.call_count == 1
    mock_set_eiger_params.assert_called_once_with(
        parameters, 17.9, 0.649, devices.eiger
    )

    # These depend on how many times the detector should be armed
    assert mock_set_path.call_count == 2
    assert mock_prepare.call_count == 2
    assert mock_collect.call_count == 2

    expected_set_path_calls = [
        call(parameters.visit, parameters.dataset, f"{parameters.filename_prefix}_01"),
        call(parameters.visit, parameters.dataset, f"{parameters.filename_prefix}_02"),
    ]
    mock_set_path.assert_has_calls(expected_set_path_calls, any_order=True)

    expected_trigger_info_1 = TriggerInfo(
        collections_per_event=20,
        number_of_events=1,
        trigger=DetectorTrigger.EXTERNAL_EDGE,
        livetime=parameters.exposure_time_s,
    )
    expected_trigger_info_2 = TriggerInfo(
        collections_per_event=10,
        number_of_events=1,
        trigger=DetectorTrigger.EXTERNAL_EDGE,
        livetime=parameters.exposure_time_s,
    )
    expected_prepare_calls = [
        call(devices.eiger, expected_trigger_info_1, wait=True),
        call(devices.eiger, expected_trigger_info_2, wait=True),
    ]
    mock_prepare.assert_has_calls(expected_prepare_calls, any_order=True)
