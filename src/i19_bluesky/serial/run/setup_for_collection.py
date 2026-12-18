from bluesky.utils import MsgGenerator

from i19_bluesky.eh2.setup_beamline import setup_beamline_for_collection
from i19_bluesky.log import LOGGER
from i19_bluesky.parameters.devices_composites import SerialCollectionEh2PandaComposite
from i19_bluesky.parameters.serial_parameters import SerialExperimentEh2
from i19_bluesky.plans.optics_hutch_control_plans import open_experiment_shutter
from i19_bluesky.serial.device_setup_plans.diffractometer_plans import (
    move_detector_stage,
    setup_sample_stage,
)
from i19_bluesky.serial.panda_plans.panda_setup_plans import setup_panda_for_rotation


# Common setup plans - detector independent (mostly)
def beamline_setup_tasks(
    parameters: SerialExperimentEh2, devices: SerialCollectionEh2PandaComposite
) -> MsgGenerator:
    """Set up devices on the beamline for a serial collection.

    Performs the following tasks:
        * Moves the beamstop into the beam
        * Moves the backlight to its out position
        * Moves the pinhole and collimator to the requested aperture
        * TBD - move the attenuator to requested transmission
        * Sets up phi start and velocity on the sample stage
        * Sets up and arms the panda
        * Moves the detector stage into place
        * Opens the experiment shutter
    """
    LOGGER.info("Setup hardware for collection")
    yield from setup_beamline_for_collection(
        parameters.aperture_request,
        devices.backlight,
        devices.beamstop,
        devices.pinhole_and_collimator,
    )
    # Set up sample stage
    LOGGER.info("Set up sample stage phi axis")
    yield from setup_sample_stage(
        parameters.panda_rotation_params, devices.serial_stages
    )
    LOGGER.info("Moving detector stage into position")
    yield from move_detector_stage(
        devices.diffractometer.det_stage,
        parameters.detector_distance_mm,
        parameters.two_theta_deg,
    )

    yield from setup_panda_for_rotation(
        parameters.panda_rotation_params, devices.panda, devices.serial_stages
    )

    # Open shutter
    yield from open_experiment_shutter(devices.shutter)
