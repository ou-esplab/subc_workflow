"""
One-time repair for a subc-forecasts group whose S (start date) axis is out of
order: emc-gefsv12_cpc-forecast held 2026-05-07 ahead of 2026-05-01..06.

Only the misplaced positions are rewritten, on the raw zarr arrays, so stored
values and encodings are unchanged. Every array with S as its first dimension is
reordered, verified in the writable session, then committed once. Before writing,
the first and last misplaced dates are compared with the local source files.

Usage: python3 arraylake/repair_start_order.py --config config.yaml [--dry-run]
       [--group emc-gefsv12_cpc-forecast]
"""
import argparse
import hashlib
import os
import sys

import numpy as np
import xarray as xr
import yaml
import zarr
from arraylake import Client

from repair_lead_coordinate import load_token


def digest(values):
    return hashlib.sha256(np.ascontiguousarray(values).tobytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description="Sort a misordered S axis in subc-forecasts")
    parser.add_argument("--config", required=True)
    parser.add_argument("--group", default="emc-gefsv12_cpc-forecast")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    with open(args.config, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    al_cfg = cfg.get("arraylake") or {}
    input_root = al_cfg.get("input_root") or cfg["paths"]["rt_root"]

    client = Client(token=load_token(os.path.dirname(os.path.abspath(__file__))))
    repo = client.get_repo(al_cfg.get("repo", "ou-subc/subc-forecasts"))
    branch = al_cfg.get("branch", "main")

    session = repo.writable_session(branch)
    group = zarr.open_group(session.store, path=args.group, mode="r+")

    raw_s = group["S"][:]
    if len(np.unique(raw_s)) != len(raw_s):
        sys.exit("✗ Duplicate start dates; not handled by this script")
    moved = np.flatnonzero(raw_s != np.sort(raw_s))
    if moved.size == 0:
        print("✓ S is already in order; nothing to do")
        return
    lo, hi = int(moved[0]), int(moved[-1]) + 1
    order = np.argsort(raw_s[lo:hi], kind="stable")
    if not np.array_equal(np.sort(raw_s[lo:hi]), np.sort(raw_s)[lo:hi]):
        sys.exit("✗ Misplaced dates are not confined to one block")

    decoded = xr.open_zarr(session.store, group=args.group, consolidated=False)
    dates = decoded["S"].values[lo:hi]
    days = [str(d)[:10] for d in dates]
    print(f"Positions {lo}-{hi - 1}")
    print(f"  current: {days}")
    print(f"  new:     {[days[i] for i in order]}")

    arrays = [name for name, arr in group.arrays() if arr.metadata.dimension_names[0] == "S"]
    print(f"Arrays to reorder: {arrays}")

    # The data must already carry the right date labels, or sorting would not be a fix.
    model = "EMC-GEFSv12_CPC"
    if args.group == f"{model.lower()}-forecast":
        for pos in (int(np.argmin(dates)), int(np.argmax(dates))):
            stamp = days[pos].replace("-", "")
            for var in decoded.data_vars:
                path = f"{input_root}/{model}/forecast/{var}/{var}_{model}_{stamp}.daily.nc"
                with xr.open_dataset(path) as src:
                    local = src[var].isel(S=0).transpose(*decoded[var].dims[1:]).values
                stored = decoded[var].isel(S=lo + pos).values
                if not np.array_equal(local.astype(stored.dtype), stored, equal_nan=True):
                    sys.exit(f"✗ {var} for {days[pos]} does not match {path}; nothing written")
                print(f"  ✓ {var} {days[pos]} matches the local file")

    if args.dry_run:
        print("[DRY RUN] No writes performed")
        return

    expected = {}
    for name in arrays:
        block = group[name][lo:hi]
        expected[name] = [digest(block[i]) for i in order]
        shape = group[name].shape
        group[name][lo:hi] = block[order]
        del block
        if group[name].shape != shape:
            sys.exit(f"✗ {name} changed shape; not committing")
        print(f"  staged {name}")

    for name in arrays:
        block = group[name][lo:hi]
        if [digest(block[i]) for i in range(hi - lo)] != expected[name]:
            sys.exit(f"✗ {name} does not verify; not committing")
        del block
    if not np.all(np.diff(group["S"][:]) > 0):
        sys.exit("✗ S is still not strictly increasing; not committing")

    snapshot = session.commit(f"Sort start dates {min(days)}..{max(days)} in {args.group}")
    print(f"✓ Committed {snapshot}")


if __name__ == "__main__":
    main()
