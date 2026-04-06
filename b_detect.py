#!/usr/bin/env python
"""
Run the detect stage of QuakeMigrate.
Author: Tonprasert W.S.
Usage: python b_detect.py --run_name KINA --task_id 0 [--config config.yaml]
"""

import argparse
import os
import yaml

from obspy.core import UTCDateTime
from quakemigrate import QuakeScan
from quakemigrate.io import Archive, read_lut, read_stations
from quakemigrate.signal.onsets import STALTAOnset


def load_config(config_path):
    with open(config_path) as f:
        return yaml.safe_load(f)


def translate_day(task_id, cfg):
    dcfg       = cfg["detect"]
    start_date = UTCDateTime(dcfg["start_date"])
    step       = dcfg["step_days"] * 86400
    start      = start_date + task_id * step
    end        = start_date + (task_id + 1) * step
    return start, end


def run_detect(run_name, task_id, threads, cfg):
    paths = cfg["paths"]
    dcfg  = cfg["detect"]
    ocfg  = dcfg["onset"]

    lut_file     = os.path.join(paths["lut"],      f"{run_name}_{cfg['lut']['suffix']}.LUT")
    station_file = os.path.join(paths["stations"], f"{run_name}.stations")

    start_time, end_time = translate_day(task_id, cfg)

    stations = read_stations(station_file)

    archive = Archive(
        stations=stations,
        archive_path=paths["archive"],
        archive_format=dcfg["archive_format"],
        channels=dcfg["channels"],
    )
    archive.resample = dcfg["resample"]
    archive.upfactor = dcfg["upfactor"]

    lut = read_lut(lut_file=lut_file)
    lut = lut.decimate(dcfg["lut_decimate"])

    onset = STALTAOnset(position=ocfg["position"], sampling_rate=ocfg["sampling_rate"])
    onset.phases = ocfg["phases"]
    onset.bandpass_filters = {k: v for k, v in ocfg["bandpass_filters"].items()}
    onset.sta_lta_windows  = {k: v for k, v in ocfg["sta_lta_windows"].items()}

    scan = QuakeScan(
        archive, lut,
        onset=onset,
        run_path=paths["runs"],
        run_name=run_name,
        log=True,
        loglevel="info",
    )
    scan.timestep = dcfg["timestep"]
    scan.threads  = threads

    scan.detect(start_time, end_time)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run_name", required=True, type=str)
    parser.add_argument("--task_id",  required=True, type=int)
    parser.add_argument("--threads",  type=int, default=None,
                        help="Override threads from config")
    parser.add_argument("--config",   default="config.yaml")
    args = parser.parse_args()

    cfg     = load_config(args.config)
    threads = args.threads if args.threads is not None else cfg["detect"]["slurm"]["threads"]

    run_detect(args.run_name, args.task_id, threads, cfg)
