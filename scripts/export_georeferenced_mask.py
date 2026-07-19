"""Export a binary mask with the exact grid of a reference GeoTIFF.

Examples:
    python scripts/export_georeferenced_mask.py reference.tif \
        --mask-npy water_mask.npy --output water_mask.tif \
        --class-name water

    python scripts/export_georeferenced_mask.py reference.tif \
        --boxes-json aircraft_detections.json \
        --output aircraft_bbox_mask.tif --class-name aircraft_bbox

The boxes JSON uses normalized ``[xmin, ymin, xmax, ymax]`` coordinates in
the range 0..1000. Box mode creates a rectangular detection mask, not an
object-silhouette segmentation mask.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import rasterio


BACKGROUND = 0
TARGET = 1
NODATA = 255
NORMALIZED_MAX = 1000.0
ALLOWED_VALUES = {BACKGROUND, TARGET, NODATA}


def validate_mask(mask: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    """Return a validated UInt8 mask with values 0, 1, or 255."""
    if mask.ndim != 2:
        raise ValueError(f"Mask must be two-dimensional, got ndim={mask.ndim}.")
    if mask.shape != shape:
        raise ValueError(f"Mask shape {mask.shape} does not match reference {shape}.")
    if not np.issubdtype(mask.dtype, np.number) and mask.dtype != np.bool_:
        raise TypeError(f"Mask dtype must be numeric or bool, got {mask.dtype}.")
    if np.issubdtype(mask.dtype, np.floating) and not np.isfinite(mask).all():
        raise ValueError("Mask contains NaN or infinite values.")

    values = {int(value) for value in np.unique(mask)}
    if not values.issubset(ALLOWED_VALUES):
        raise ValueError(
            f"Mask contains unsupported values {sorted(values)}; "
            f"allowed values are {sorted(ALLOWED_VALUES)}."
        )
    return mask.astype("uint8", copy=False)


def load_npy_mask(path: Path, shape: tuple[int, int]) -> np.ndarray:
    mask = np.load(path, allow_pickle=False)
    return validate_mask(mask, shape)


def normalized_boxes_to_mask(
    path: Path,
    width: int,
    height: int,
) -> tuple[np.ndarray, int]:
    """Rasterize normalized axis-aligned boxes as rectangular mask regions."""
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    declared_size = payload.get("image_size")
    if declared_size != [width, height]:
        raise ValueError(
            "JSON image_size must exactly match the reference GeoTIFF: "
            f"JSON={declared_size}, reference={[width, height]}."
        )
    if payload.get("coordinate_system") != "normalized_0_1000_xyxy":
        raise ValueError(
            "coordinate_system must be 'normalized_0_1000_xyxy'."
        )

    detections = payload.get("detections")
    if not isinstance(detections, list):
        raise TypeError("detections must be a list.")

    mask = np.zeros((height, width), dtype="uint8")
    for index, detection in enumerate(detections):
        if not isinstance(detection, dict):
            raise TypeError(f"detections[{index}] must be an object.")
        bbox = detection.get("bbox")
        if not isinstance(bbox, list) or len(bbox) != 4:
            raise ValueError(f"detections[{index}].bbox must have four values.")
        try:
            xmin, ymin, xmax, ymax = (float(value) for value in bbox)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"detections[{index}].bbox contains a non-numeric value."
            ) from exc

        if not all(np.isfinite([xmin, ymin, xmax, ymax])):
            raise ValueError(f"detections[{index}].bbox contains NaN or infinity.")
        if not (0 <= xmin < xmax <= NORMALIZED_MAX):
            raise ValueError(f"detections[{index}] has invalid x coordinates: {bbox}.")
        if not (0 <= ymin < ymax <= NORMALIZED_MAX):
            raise ValueError(f"detections[{index}] has invalid y coordinates: {bbox}.")

        col_min = int(np.floor(xmin / NORMALIZED_MAX * width))
        col_max = int(np.ceil(xmax / NORMALIZED_MAX * width))
        row_min = int(np.floor(ymin / NORMALIZED_MAX * height))
        row_max = int(np.ceil(ymax / NORMALIZED_MAX * height))

        col_min = int(np.clip(col_min, 0, width - 1))
        col_max = int(np.clip(col_max, col_min + 1, width))
        row_min = int(np.clip(row_min, 0, height - 1))
        row_max = int(np.clip(row_max, row_min + 1, height))
        mask[row_min:row_max, col_min:col_max] = TARGET

    return mask, len(detections)


def export_mask(
    reference_path: Path,
    output_path: Path,
    class_name: str,
    mask_npy: Path | None,
    boxes_json: Path | None,
) -> dict[str, Any]:
    if reference_path.resolve() == output_path.resolve():
        raise ValueError("Output must not overwrite the reference GeoTIFF.")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with rasterio.open(reference_path) as src:
        if src.crs is None:
            raise ValueError("The reference GeoTIFF has no CRS.")
        if src.width <= 0 or src.height <= 0:
            raise ValueError("The reference GeoTIFF has an invalid shape.")

        if mask_npy is not None:
            mask = load_npy_mask(mask_npy, src.shape)
            input_path = mask_npy
            geometry_type = "pixel_segmentation"
            detection_count: int | None = None
        elif boxes_json is not None:
            mask, detection_count = normalized_boxes_to_mask(
                boxes_json,
                width=src.width,
                height=src.height,
            )
            input_path = boxes_json
            geometry_type = "axis_aligned_detection_boxes"
        else:
            raise ValueError("Either mask_npy or boxes_json is required.")

        source_valid = src.dataset_mask() > 0
        mask = mask.copy()
        mask[~source_valid] = NODATA
        mask = validate_mask(mask, src.shape)

        profile = src.profile.copy()
        # RGB-oriented creation options can be invalid for a single-band mask.
        for incompatible_key in (
            "photometric",
            "interleave",
            "blockxsize",
            "blockysize",
        ):
            profile.pop(incompatible_key, None)
        profile.update(
            driver="GTiff",
            count=1,
            dtype="uint8",
            nodata=NODATA,
            compress="DEFLATE",
            tiled=True,
        )

        with rasterio.open(output_path, "w", **profile) as dst:
            dst.write(mask, 1)
            dst.set_band_description(1, f"Binary mask: {class_name}")
            dst.update_tags(
                class_name=class_name,
                geometry_type=geometry_type,
                background_value=str(BACKGROUND),
                target_value=str(TARGET),
                nodata_value=str(NODATA),
                reference_file=reference_path.name,
                mask_source=input_path.name,
            )

        reference_grid = {
            "crs": str(src.crs),
            "transform": tuple(src.transform),
            "bounds": tuple(src.bounds),
            "resolution": tuple(src.res),
            "shape": src.shape,
        }

    with rasterio.open(output_path) as dst:
        # Reading all bands and selecting the first avoids a Rasterio 1.5.0 /
        # NumPy 2.5 deprecation warning raised by the single-index read path.
        output_values = {int(value) for value in np.unique(dst.read()[0])}
        checks = {
            "crs": str(dst.crs) == reference_grid["crs"],
            "transform": tuple(dst.transform) == reference_grid["transform"],
            "bounds": tuple(dst.bounds) == reference_grid["bounds"],
            "resolution": tuple(dst.res) == reference_grid["resolution"],
            "shape": dst.shape == reference_grid["shape"],
            "dtype": dst.dtypes == ("uint8",),
            "nodata": dst.nodata == NODATA,
            "values": output_values.issubset(ALLOWED_VALUES),
        }

    if not all(checks.values()):
        raise RuntimeError(f"Output validation failed: {checks}")

    report: dict[str, Any] = {
        "reference": str(reference_path),
        "mask_source": str(input_path),
        "output": str(output_path),
        "class_name": class_name,
        "geometry_type": geometry_type,
        "detection_count": detection_count,
        "mask_values": {"background": 0, "target": 1, "nodata": 255},
        "pixel_counts": {
            "background": int(np.count_nonzero(mask == BACKGROUND)),
            "target": int(np.count_nonzero(mask == TARGET)),
            "nodata": int(np.count_nonzero(mask == NODATA)),
        },
        "grid": reference_grid,
        "checks": checks,
    }
    report_path = output_path.with_suffix(".metadata.json")
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export a georeferenced UInt8 mask from NPY or box JSON."
    )
    parser.add_argument("reference", type=Path, help="Reference GeoTIFF")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--mask-npy", type=Path, help="Same-shape 0/1/255 NPY mask")
    source.add_argument(
        "--boxes-json",
        type=Path,
        help="Detection JSON using normalized_0_1000_xyxy coordinates",
    )
    parser.add_argument("--output", type=Path, required=True, help="Output GeoTIFF")
    parser.add_argument("--class-name", required=True, help="Mask class name")
    args = parser.parse_args()

    report = export_mask(
        reference_path=args.reference,
        output_path=args.output,
        class_name=args.class_name,
        mask_npy=args.mask_npy,
        boxes_json=args.boxes_json,
    )
    print(json.dumps(report["checks"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
