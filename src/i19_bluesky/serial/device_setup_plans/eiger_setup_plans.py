from pathlib import Path
from typing import cast

import bluesky.plan_stubs as bps
from bluesky.utils import MsgGenerator
from daq_config_server.models.lookup_tables import DetectorXYLookupTable
from dodal.common.beamlines.beamline_utils import get_config_client, get_path_provider
from dodal.common.types import UpdatingPathProvider
from dodal.devices.detector.det_dim_constants import DetectorSize, DetectorSizeConstants
from dodal.devices.util.lookup_tables import linear_interpolation_lut
from ophyd_async.fastcs.eiger import EigerDetector

from i19_bluesky.log import LOGGER
from i19_bluesky.parameters.serial_parameters import SerialExperimentEh2

BEAM_XY_TABLE_PATH = (
    "/dls_sw/i19-2/software/daq_configuration/lookup/DetDistToBeamXYConverterE4M.txt"
)


def _convert_beam_centre_to_pixels(
    beam_centre_mm: tuple[float, float],
    image_size_mm: DetectorSize,
    image_size_px: DetectorSize,
) -> tuple[float, float]:
    beam_x_px = beam_centre_mm[0] * image_size_px.width / image_size_mm.width
    beam_y_px = beam_centre_mm[1] * image_size_px.height / image_size_mm.height
    LOGGER.info(f"Beam centre in pixels: {beam_x_px}, {beam_y_px}")

    return (beam_x_px, beam_y_px)


def _read_converter_lut():
    config_client = get_config_client()
    lut_contents = config_client.get_file_contents(
        BEAM_XY_TABLE_PATH, DetectorXYLookupTable
    )
    return lut_contents.columns


def calculate_beam_centre_from_lut(
    detector_distance_mm: float, det_size_constants: DetectorSizeConstants
) -> tuple[float, float]:
    """Use the lookup table to find the beam centre position in mm and return it in
    pixels.

    Args:
        detector_distance_mm (float): The detector distance in mm from the parameters.
        det_size_constants (DetectorSizeConstants): The detector size parameters.

    Returns:
        tuple[float, float]: x and y positions of beam centre, in pixels.
    """
    LOGGER.debug("Read beam centre conversion LUT")
    lut_columns = _read_converter_lut()

    interpolate_x = linear_interpolation_lut(lut_columns[0], lut_columns[1])
    beam_x_mm = interpolate_x(detector_distance_mm)
    interpolate_y = linear_interpolation_lut(lut_columns[0], lut_columns[2])
    beam_y_mm = interpolate_y(detector_distance_mm)

    beam_centre_px = _convert_beam_centre_to_pixels(
        (beam_x_mm, beam_y_mm),
        det_size_constants.det_dimension,
        det_size_constants.det_size_pixels,
    )

    LOGGER.info(f"Found beam centre at {beam_centre_px} pixels.")
    return beam_centre_px


def set_eiger_params(
    parameters: SerialExperimentEh2,
    energy: float,
    wavelength: float,
    eiger: EigerDetector,
    wait: bool = True,
    group: str = "eiger_setup",
) -> MsgGenerator:
    LOGGER.info("Set up eiger detector for collection")
    beam_centre = calculate_beam_centre_from_lut(
        parameters.detector_distance_mm,
        parameters.detector_constants.DET_SIZE_CONSTANTS,
    )
    yield from bps.abs_set(eiger.detector.photon_energy, energy * 1000, group=group)
    yield from bps.abs_set(
        eiger.detector.detector_distance, parameters.detector_distance_mm, group=group
    )
    yield from bps.abs_set(eiger.detector.beam_center_x, beam_centre[0], group=group)
    yield from bps.abs_set(eiger.detector.beam_center_y, beam_centre[1], group=group)
    yield from bps.abs_set(eiger.detector.omega_start, 0, group=group)
    yield from bps.abs_set(eiger.detector.omega_increment, 0, group=group)
    yield from bps.abs_set(
        eiger.detector.wavelength,  # type:ignore
        wavelength,
        group=group,
    )
    yield from bps.abs_set(
        eiger.detector.two_theta_start,  # type:ignore
        parameters.two_theta_deg,
        group=group,
    )
    yield from bps.abs_set(
        eiger.detector.phi_start,  # type:ignore
        parameters.rot_axis_start,
        group=group,
    )
    yield from bps.abs_set(
        eiger.detector.phi_increment,  # type:ignore
        parameters.rot_axis_increment,
        group=group,
    )
    yield from bps.abs_set(
        eiger.detector.chi_start,  # type:ignore
        0,
        group=group,
    )
    yield from bps.abs_set(
        eiger.detector.chi_increment,  # type:ignore
        0,
        group=group,
    )
    yield from bps.abs_set(
        eiger.detector.kappa_start,  # type:ignore
        0,
        group=group,
    )
    yield from bps.abs_set(
        eiger.detector.kappa_increment,  # type:ignore
        0,
        group=group,
    )
    if wait:
        yield from bps.wait(group)


def set_collection_directory_and_filename(
    visit_directory: Path,
    dataset_directory: str,
    filename_prefix: str,
) -> MsgGenerator:
    """Update root folder for collection and filename"""
    full_path = visit_directory / dataset_directory
    full_path.mkdir(parents=True, exist_ok=True)

    async def set_directory_and_prefix():
        LOGGER.debug("Getting path provider")

        await cast(UpdatingPathProvider, get_path_provider()).update(
            directory=visit_directory,
            subdirectory=dataset_directory,
            prefix=filename_prefix,
        )

    futures = yield from bps.wait_for([set_directory_and_prefix])
    return futures[0].result()
