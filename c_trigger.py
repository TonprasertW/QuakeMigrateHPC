# -*- coding: utf-8 -*-
"""
Run the trigger stage of QuakeMigrate.
Author: Conor Bacon / Tonprasert W.S.
Usage: python c_trigger.py --run_name KINA --run_subname median108_6 --task_id 0
                           [--config config.yaml]
"""

import argparse
import os
import yaml
import pandas as pd
import polars as pl

from obspy.core import UTCDateTime
from quakemigrate.io import read_lut
from quakemigrate.signal import Trigger


def load_config(config_path):
    with open(config_path) as f:
        return yaml.safe_load(f)


def translate_day(task_id, cfg):
    tcfg       = cfg["trigger"]
    start_date = UTCDateTime(tcfg["start_date"])
    step       = tcfg["step_days"] * 86400
    start      = start_date + task_id * step
    end        = start_date + (task_id + 1) * step
    return start, end


def run_trigger(run_name, run_subname, task_id, cfg):
    paths = cfg["paths"]
    tcfg  = cfg["trigger"]
    
    lut_file = os.path.join(paths["lut"], f"{run_name}_{cfg['lut']['suffix']}.LUT")

    start_time, end_time = translate_day(task_id, cfg)

    lut  = read_lut(lut_file=lut_file)
    trig = Trigger(lut, run_path=paths["runs"], run_name=run_name, trigger_name=run_subname)

    trig.marginal_window       = tcfg["marginal_window"]
    trig.min_event_interval    = tcfg["min_event_interval"]
    trig.normalise_coalescence = tcfg["normalise_coalescence"]
    trig.smooth_coa            = tcfg["smooth_coa"]
    trig.smoothing_params      = tcfg["smoothing_params"]

    method = tcfg["threshold_method"]
    trig.threshold_method = method

    if method == "static":
        trig.static_threshold = tcfg["static_threshold"]
    elif method == "mad":
        trig.median_window_length = tcfg["median_window_length"]
        trig.median_multiplier    = tcfg["median_multiplier"]
        trig.mad_window_length    = tcfg["mad_window_length"]
        trig.mad_multiplier       = tcfg["mad_multiplier"]

    df  = pd.read_csv(cfg["paths"]["regions_csv"])
    row = df.loc[df["RegionID"] == run_name]
    region = [
        row["minLon"].values[0], row["minLat"].values[0], -1.0,
        row["maxLon"].values[0], row["maxLat"].values[0],  30,
    ]

    trig.trigger(start_time, end_time, interactive_plot=False, region=region)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run_name",    required=True, type=str)
    parser.add_argument("--run_subname", required=True, type=str)
    parser.add_argument("--task_id",     required=True, type=int)
    parser.add_argument("--config",      default="config.yaml")
    args = parser.parse_args()

    cfg = load_config(args.config)
    run_trigger(args.run_name, args.run_subname, args.task_id, cfg)
