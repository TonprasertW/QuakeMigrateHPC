# -*- coding: utf-8 -*-
"""
Run the locate stage of QuakeMigrate.
Author: Tonprasert W.S.
Usage: python d_locate.py --run_name KINA --run_subname median108_6
                          --task_file events.csv [--config config.yaml]
"""

import argparse
import os
import yaml

from obspy.core import AttribDict, UTCDateTime
from quakemigrate import QuakeScan
from quakemigrate.io import Archive, read_lut, read_response_inv, read_stations
from quakemigrate.signal.onsets import STALTAOnset
from quakemigrate.signal.pickers import GaussianPicker
from quakemigrate.signal.local_mag import LocalMag


def load_config(config_path):
    with open(config_path) as f:
        return yaml.safe_load(f)


def run_locate(run_name, run_subname, task_file, threads, cfg):
    paths = cfg["paths"]
    lcfg  = cfg["locate"]
    ocfg  = lcfg["onset"]

    lut_file      = os.path.join(paths["lut"],       f"{run_name}_{cfg['lut']['suffix']}.LUT")
    station_file  = os.path.join(paths["stations"],  f"{run_name}.stations")
    response_file = os.path.join(paths["responses"], lcfg["response_file"])

    stations     = read_stations(station_file)
    response_inv = read_response_inv(response_file)

    response_params            = AttribDict()
    response_params.water_level = lcfg["response_params"]["water_level"]

    archive = Archive(
        stations=stations,
        archive_path=paths["archive"],
        archive_format=lcfg["archive_format"],
        channels=lcfg["channels"],
        response_inv=response_inv,
        response_removal_params=response_params,
    )
    archive.resample = lcfg["resample"]
    archive.upfactor = lcfg["upfactor"]

    amp_params               = AttribDict()
    amp_params.signal_window = lcfg["amp_params"]["signal_window"]

    mag_params              = AttribDict()
    mag_params.A0           = lcfg["mag_params"]["A0"]
    mag_params.amp_feature  = lcfg["mag_params"]["amp_feature"]
    mag_params.use_hyp_dist = lcfg["mag_params"]["use_hyp_dist"]

    mags = LocalMag(amp_params=amp_params, mag_params=mag_params, plot_amplitudes=True)

    lut = read_lut(lut_file=lut_file)

    onset = STALTAOnset(position=ocfg["position"], sampling_rate=ocfg["sampling_rate"])
    onset.phases           = ocfg["phases"]
    onset.bandpass_filters = {k: v for k, v in ocfg["bandpass_filters"].items()}
    onset.sta_lta_windows  = {k: v for k, v in ocfg["sta_lta_windows"].items()}

    picker            = GaussianPicker(onset=onset)
    picker.plot_picks = True

    scan = QuakeScan(
        archive, lut,
        onset=onset,
        picker=picker,
        run_path=paths["runs"],
        run_name=run_name,
        run_subname=run_subname,
        log=True,
        mags=mags,
    )
    scan.marginal_window     = lcfg["marginal_window"]
    scan.threads             = threads
    scan.plot_event_video    = lcfg["plot_event_video"]
    scan.plot_event_summary  = lcfg["plot_event_summary"]
    scan.write_cut_waveforms = lcfg["write_cut_waveforms"]

    scan.locate(trigger_file=task_file)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run_name",    required=True, type=str)
    parser.add_argument("--run_subname", required=True, type=str)
    parser.add_argument("--task_file",   required=True, type=str)
    parser.add_argument("--threads",     type=int, default=None,
                        help="Override threads from config")
    parser.add_argument("--config",      default="config.yaml")
    args = parser.parse_args()

    cfg     = load_config(args.config)
    threads = args.threads if args.threads is not None else cfg["locate"]["slurm"]["threads"]

    run_locate(args.run_name, args.run_subname, args.task_file, threads, cfg)
