"""Copy a GeoTIFF without changing its grid or pixel values.

Usage:
    python scripts/preserve_geotiff.py input.tif output_georeferenced.tif
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window


def copy_geotiff(src_path: Path, dst_path: Path) -> None:
    if src_path.resolve() == dst_path.resolve():
        raise ValueError("The output must not overwrite the input file.")

    with rasterio.open(src_path) as src:
        profile = src.profile.copy()
        profile.update(driver="GTiff", tiled=True, compress="DEFLATE")

        dataset_tags = src.tags()
        band_tags = [src.tags(i) for i in src.indexes]
        descriptions = src.descriptions
        units = src.units
        scales = src.scales
        offsets = src.offsets

        with rasterio.open(dst_path, "w", **profile) as dst:
            for _, window in src.block_windows(1):
                dst.write(src.read(window=window), window=window)

            dst.update_tags(**dataset_tags)
            dst.scales = scales
            dst.offsets = offsets

            for i in src.indexes:
                dst.update_tags(i, **band_tags[i - 1])
                if descriptions[i - 1] is not None:
                    dst.set_band_description(i, descriptions[i - 1])
                if units[i - 1] is not None:
                    dst.set_band_unit(i, units[i - 1])


def validate(src_path: Path, dst_path: Path) -> dict[str, bool]:
    with rasterio.open(src_path) as src, rasterio.open(dst_path) as dst:
        checks = {
            "crs": src.crs == dst.crs,
            "transform": src.transform == dst.transform,
            "bounds": src.bounds == dst.bounds,
            "shape": src.shape == dst.shape,
            "count": src.count == dst.count,
            "dtypes": src.dtypes == dst.dtypes,
            "nodata": src.nodata == dst.nodata,
            "scales": src.scales == dst.scales,
            "offsets": src.offsets == dst.offsets,
        }

        sample = Window(
            col_off=0,
            row_off=0,
            width=min(128, src.width),
            height=min(128, src.height),
        )
        checks["sample_pixels"] = np.array_equal(
            src.read(window=sample),
            dst.read(window=sample),
            equal_nan=True,
        )
        return checks


def metadata(path: Path) -> dict[str, object]:
    with rasterio.open(path) as dataset:
        return {
            "path": str(path),
            "driver": dataset.driver,
            "crs": str(dataset.crs) if dataset.crs is not None else None,
            "transform": tuple(dataset.transform),
            "bounds": tuple(dataset.bounds),
            "width": dataset.width,
            "height": dataset.height,
            "count": dataset.count,
            "dtypes": dataset.dtypes,
            "nodata": dataset.nodata,
            "scales": dataset.scales,
            "offsets": dataset.offsets,
            "descriptions": dataset.descriptions,
            "units": dataset.units,
        }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    copy_geotiff(args.input, args.output)
    checks = validate(args.input, args.output)

    report = {
        "input": metadata(args.input),
        "output": metadata(args.output),
        "checks": checks,
    }
    report_path = args.output.with_suffix(".metadata.json")
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    print(json.dumps(checks, ensure_ascii=False, indent=2))
    if not all(checks.values()):
        raise SystemExit("GeoTIFF validation failed")


if __name__ == "__main__":
    main()
