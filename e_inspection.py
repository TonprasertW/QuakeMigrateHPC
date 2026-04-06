"""
Event Inspection - Web Interface
=================================
1. Reads config.yaml for region / run settings.
2. Scans locate *.event files with polars and saves the raw catalog to
       outputs/CAT/<reg_id>/raw.csv
3. Serves a Flask browser UI for manual event labelling.
4. On save: writes outputs/CAT/<reg_id>/inspected.csv containing only
   true events (label == 1) joined with full raw catalog columns.

Usage:
    python e_inspection.py [--config config.yaml]

Then on your LOCAL machine:
    ssh -L 5000:localhost:5000 <hpc-server>
    open http://localhost:5000
"""

import argparse
import glob
import os
import pathlib
import subprocess

import numpy as np
import polars as pl
import yaml
from flask import Flask, redirect, request, send_file, url_for

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
parser = argparse.ArgumentParser()
parser.add_argument("--config", default="config.yaml")
args = parser.parse_args()

with open(args.config) as f:
    cfg = yaml.safe_load(f)

work_dir  = pathlib.Path(cfg["project"]["work_dir"])
runs_dir  = pathlib.Path(cfg["paths"]["runs"])
if not runs_dir.is_absolute():
    runs_dir = work_dir / runs_dir

insp_cfg      = cfg["inspection"]
REG_ID        = insp_cfg["reg_id"]
RUN_NAME      = insp_cfg["run_name"]
COV_THRESHOLD = float(insp_cfg.get("cov_threshold", 12.5))
PORT          = int(insp_cfg.get("port", 5000))

locate_dir    = runs_dir / REG_ID / "locate" / RUN_NAME
events_glob   = str(locate_dir / "events" / "*.event")
summary_tmpl  = str(locate_dir / "summaries" / f"*_{RUN_NAME}_{{evid}}_EventSummary.pdf")

cat_dir       = work_dir / "outputs" / "CAT" / REG_ID
raw_csv       = cat_dir / "raw.csv"
inspected_csv = cat_dir / "inspected.csv"
progress_csv  = cat_dir / "inspection_progress.csv"   # (EventID, Covariance, Label)

EVENTS_DIR    = str(locate_dir / "summaries" / "events") + "/"

# ---------------------------------------------------------------------------
# Step 1 – build raw catalog from *.event files
# ---------------------------------------------------------------------------
cat_dir.mkdir(parents=True, exist_ok=True)

print(f"Scanning events: {events_glob}")
raw_df = (
    pl.scan_csv(events_glob, infer_schema_length=1000)
    .collect()
)
raw_df.write_csv(raw_csv)
print(f"Raw catalog: {len(raw_df)} events  →  {raw_csv}")

# Convert to pandas for the rest of the workflow (small enough)
events_pd = raw_df.to_pandas()

# ---------------------------------------------------------------------------
# Step 2 – load existing inspection progress
# ---------------------------------------------------------------------------
try:
    progress = pl.read_csv(progress_csv).to_pandas()
    inspected_ids = set(progress["EventID"].values)
except FileNotFoundError:
    import pandas as pd
    progress = pd.DataFrame(columns=["EventID", "Covariance", "Label"])
    inspected_ids = set()

# ---------------------------------------------------------------------------
# Step 3 – build inspection queue
# ---------------------------------------------------------------------------
import pandas as pd  # noqa: E402 (needed above for empty df)

session_results: list[tuple] = []   # (evid, cov, label) added this session
auto_reject_rows: list[dict] = []

queue: list[dict] = []
for _, event in events_pd.iterrows():
    if event.EventID in inspected_ids:
        continue
    cov = float(np.cbrt(event["COV_ErrX"] * event["COV_ErrY"] * event["COV_ErrZ"]))
    if cov >= COV_THRESHOLD:
        auto_reject_rows.append({"EventID": event.EventID, "Covariance": cov, "Label": 0})
        continue
    pdf_matches = glob.glob(summary_tmpl.format(evid=event.EventID))
    queue.append({
        "evid": event.EventID,
        "cov":  cov,
        "pdf":  pdf_matches[0] if pdf_matches else None,
    })

state = {"index": 0, "saved": False}

# ---------------------------------------------------------------------------
# Persist helpers
# ---------------------------------------------------------------------------

def _save_progress() -> pd.DataFrame:
    """Append session results + auto-rejections to progress CSV."""
    rows = [{"EventID": evid, "Covariance": cov, "Label": label}
            for evid, cov, label in session_results]
    rows.extend(auto_reject_rows)
    updated = pd.concat([progress, pd.DataFrame(rows)], ignore_index=True)
    updated.to_csv(progress_csv, index=False)
    return updated


def _save_inspected(prog_df: pd.DataFrame):
    """Join progress (label==1) with raw catalog columns → inspected.csv."""
    true_ids = set(prog_df.loc[prog_df["Label"] == 1, "EventID"].values)
    inspected = events_pd[events_pd["EventID"].isin(true_ids)].copy()
    inspected.to_csv(inspected_csv, index=False)
    return inspected


def save_all():
    prog = _save_progress()
    ins  = _save_inspected(prog)
    state["saved"] = True
    return prog, ins


# ---------------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------------
app = Flask(__name__)


def _page(body: str, *, title: str = "Event Inspection") -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{title}</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: sans-serif; background: #1a1a2e; color: #eee; height: 100vh;
            display: flex; flex-direction: column; }}
    header {{ background: #16213e; padding: 12px 20px; display: flex;
              align-items: center; justify-content: space-between; flex-shrink: 0; }}
    header h1 {{ font-size: 1.1rem; }}
    header .meta {{ font-size: 0.85rem; color: #aaa; }}
    .toolbar {{ background: #0f3460; padding: 10px 20px; display: flex;
                gap: 12px; align-items: center; flex-shrink: 0; }}
    .toolbar form {{ display: inline; }}
    button {{ padding: 8px 22px; border: none; border-radius: 4px; cursor: pointer;
              font-size: 0.95rem; font-weight: bold; transition: opacity .15s; }}
    button:hover {{ opacity: 0.85; }}
    .btn-real  {{ background: #4caf50; color: #fff; }}
    .btn-noise {{ background: #e53935; color: #fff; }}
    .btn-save  {{ background: #ffa726; color: #111; }}
    .btn-skip  {{ background: #555;    color: #eee; }}
    .pdf-frame {{ flex: 1; width: 100%; border: none; }}
    .done-box  {{ margin: 80px auto; text-align: center; max-width: 500px; }}
    .done-box h2 {{ font-size: 1.6rem; margin-bottom: 16px; }}
    .done-box p  {{ color: #aaa; margin-bottom: 8px; }}
    .info      {{ font-size: 0.85rem; color: #ccc; margin-left: auto; }}
    .warn      {{ color: #ffa726; }}
    code       {{ background: #333; padding: 2px 6px; border-radius: 3px;
                  font-size: 0.85rem; }}
  </style>
</head>
<body>
{body}
</body>
</html>"""


def _event_page(item: dict, idx: int, total: int) -> str:
    evid    = item["evid"]
    cov     = item["cov"]
    has_pdf = item["pdf"] is not None
    pdf_src = f"/pdf/{evid}" if has_pdf else None

    pdf_section = (
        f'<iframe class="pdf-frame" src="{pdf_src}"></iframe>'
        if has_pdf else
        '<div style="flex:1;display:flex;align-items:center;justify-content:center;">'
        f'<p class="warn">PDF not found for event {evid}</p></div>'
    )

    return _page(f"""
  <header>
    <h1>Event Inspection &mdash; {REG_ID} / {RUN_NAME} &mdash; {evid}</h1>
    <span class="meta">
      Cov: {cov:.3f} &nbsp;|&nbsp;
      Event {idx+1} of {total} &nbsp;|&nbsp;
      {len(session_results)} labelled this session
    </span>
  </header>
  <div class="toolbar">
    <form method="post" action="/label">
      <input type="hidden" name="evid"  value="{evid}">
      <input type="hidden" name="cov"   value="{cov}">
      <input type="hidden" name="label" value="1">
      <button class="btn-real" type="submit">&#10003; Real event (1)</button>
    </form>
    <form method="post" action="/label">
      <input type="hidden" name="evid"  value="{evid}">
      <input type="hidden" name="cov"   value="{cov}">
      <input type="hidden" name="label" value="0">
      <button class="btn-noise" type="submit">&#10007; Noise (0)</button>
    </form>
    <form method="post" action="/label">
      <input type="hidden" name="evid"  value="{evid}">
      <input type="hidden" name="cov"   value="{cov}">
      <input type="hidden" name="label" value="skip">
      <button class="btn-skip" type="submit">Skip</button>
    </form>
    <span class="info">
      Auto-rejected (cov&ge;{COV_THRESHOLD}): {len(auto_reject_rows)}
      &nbsp;|&nbsp;
      Raw catalog: <code>{raw_csv.name}</code>
    </span>
    <form method="get" action="/save" style="margin-left:12px;">
      <button class="btn-save" type="submit">&#128190; Save &amp; quit</button>
    </form>
  </div>
  {pdf_section}
""", title=f"Event {evid}")


@app.route("/")
def index():
    if state["saved"]:
        return redirect(url_for("done"))
    while state["index"] < len(queue):
        return _event_page(queue[state["index"]], state["index"], len(queue))
    # All events processed – auto-save
    save_all()
    return redirect(url_for("done"))


@app.route("/label", methods=["POST"])
def label():
    evid = request.form["evid"]
    cov  = float(request.form["cov"])
    lbl  = request.form["label"]

    if lbl != "skip":
        lbl_val = int(lbl)
        session_results.append((evid, cov, lbl_val))
        if lbl_val == 1:
            pdf_matches = glob.glob(summary_tmpl.format(evid=evid))
            if pdf_matches:
                dest = str(locate_dir / "summaries" / "events")
                os.makedirs(dest, exist_ok=True)
                subprocess.run(["mv", pdf_matches[0], dest + "/"], check=False)

    state["index"] += 1
    return redirect(url_for("index"))


@app.route("/pdf/<evid>")
def serve_pdf(evid: str):
    matches = glob.glob(summary_tmpl.format(evid=evid))
    if not matches:
        return "PDF not found", 404
    return send_file(matches[0], mimetype="application/pdf")


@app.route("/save")
def save():
    prog, ins = save_all()
    return redirect(url_for("done"))


@app.route("/done")
def done():
    try:
        prog = pl.read_csv(progress_csv).to_pandas()
    except FileNotFoundError:
        prog = progress

    total   = len(prog)
    n_real  = int((prog["Label"] == 1).sum())
    n_noise = int((prog["Label"] == 0).sum())
    ftr     = 100 * n_noise / total if total else 0
    
    save()
    body = f"""
  <div class="done-box">
    <h2>Inspection complete</h2>
    <p>Total inspected: <strong>{total}</strong></p>
    <p>Real events:     <strong>{n_real}</strong></p>
    <p>Noise / rejected: <strong>{n_noise}</strong></p>
    <p>False trigger rate: <strong>{ftr:.1f}%</strong></p>
    <hr style="margin:20px 0;border-color:#444;">
    <p style="color:#4caf50;">
      Raw catalog  &rarr; <code>{raw_csv}</code>
    </p>
    <p style="color:#4caf50;margin-top:8px;">
      Inspected catalog &rarr; <code>{inspected_csv}</code>
    </p>
    <p style="margin-top:20px;color:#aaa;font-size:0.85rem;">
      You can close this tab and stop the server (Ctrl-C).
    </p>
  </div>"""
    return _page(body, title="Done")


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print(f"Region / run  : {REG_ID} / {RUN_NAME}")
    print(f"Raw catalog   : {raw_csv}")
    print(f"Inspected out : {inspected_csv}")
    print(f"Progress      : {progress_csv}")
    print()
    print(f"Events to inspect : {len(queue)}")
    print(f"Auto-rejected     : {len(auto_reject_rows)}  (covariance >= {COV_THRESHOLD})")
    print(f"Already done      : {len(inspected_ids)}")
    print()
    print(f"Open in browser   : http://localhost:{PORT}")
    print(f"SSH tunnel cmd    : ssh -L {PORT}:localhost:{PORT} <your-hpc-server>")
    print()
    app.run(host="127.0.0.1", port=PORT, debug=False)
