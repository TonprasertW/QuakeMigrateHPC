'''
Generate QuakeMigrate lookup tables (LUT) for each region in Selected_Region.csv.
Author: Tonprasert W,S.
Usage: python a_lut.py [--config config.yaml]
'''
import argparse
import os
import yaml
import pandas as pd


def load_config(config_path):
    with open(config_path) as f:
        return yaml.safe_load(f)


def make_lut(row, cfg):
    from obspy.core import AttribDict
    from pyproj import Proj
    from quakemigrate.io import read_stations, read_vmodel
    from quakemigrate.lut import compute_traveltimes

    paths   = cfg["paths"]
    lut_cfg = cfg["lut"]

    lut_file     = os.path.join(paths["lut"],      f"{row['RegionID']}_{lut_cfg['suffix']}.LUT")
    station_file = os.path.join(paths["stations"], f"{row['RegionID']}.stations")
    vmodel_file  = os.path.join(paths["vmodels"],  lut_cfg["vmodel_file"])

    print(f"Building LUT for region: {row['RegionID']}")

    stations = read_stations(station_file)
    vmod     = read_vmodel(vmodel_file)

    cproj = Proj(proj="longlat", ellps="WGS84", datum="WGS84", no_defs=True)
    gproj = Proj(
        proj="lcc",
        lon_0 = (row["minLon_Detect"] + row["maxLon_Detect"]) / 2,
        lat_0 = (row["minLat_Detect"] + row["minLat_Detect"]) / 2,
        lat_1 =  row["minLat_Detect"] + 0.25 * (row["maxLat_Detect"] - row["minLat_Detect"]),
        lat_2 =  row["maxLat_Detect"] - 0.25 * (row["maxLat_Detect"] - row["minLat_Detect"]),
        datum="WGS84", ellps="WGS84", units="km", no_defs=True,
    )

    grid_spec = AttribDict()
    grid_spec.ll_corner    = [row["minLon_Detect"], row["minLat_Detect"], row["minDepth"]]
    grid_spec.ur_corner    = [row["maxLon_Detect"], row["maxLat_Detect"], row["maxDepth"]]
    grid_spec.node_spacing = lut_cfg["node_spacing"]
    grid_spec.grid_proj    = gproj
    grid_spec.coord_proj   = cproj

    print("Generating skfmm LUT...")
    compute_traveltimes(grid_spec, stations, method="1dnlloc", vmod=vmod,
                        log=True, save_file=lut_file)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml", help="Path to YAML config file")
    args = parser.parse_args()

    cfg = load_config(args.config)

    os.makedirs(cfg["paths"]["lut"], exist_ok=True)

    df = pd.read_csv(cfg["paths"]["regions_csv"], comment = "#")
    for _, row in df.iterrows():
        make_lut(row, cfg)
