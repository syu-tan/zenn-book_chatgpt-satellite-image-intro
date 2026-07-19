"""Create deterministic, non-observational raster data for tests and examples.

The generated files are synthetic and contain no real satellite observations.
They exercise CRS, affine transform, NoData, pixel masks, and normalized boxes.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.transform import from_origin


WIDTH = 64
HEIGHT = 48
CRS = "EPSG:6677"
TRANSFORM = from_origin(500_000.0, 3_950_000.0, 10.0, 10.0)
RASTER_NODATA = 65_535


def create_dummy_data(output_dir: Path) -> dict[str, Path]:
    """Create a small reference raster, water mask, and aircraft boxes."""
    output_dir.mkdir(parents=True, exist_ok=True)

    reference_path = output_dir / "dummy_reference.tif"
    water_mask_path = output_dir / "dummy_water_mask.npy"
    aircraft_boxes_path = output_dir / "dummy_aircraft_boxes.json"
    metadata_path = output_dir / "dummy_metadata.json"

    rows, cols = np.indices((HEIGHT, WIDTH), dtype="uint16")
    red = 1_000 + cols * 10 + rows * 2
    green = 1_500 + cols * 6 + rows * 4
    blue = 2_000 + cols * 3 + rows * 8
    raster = np.stack([red, green, blue]).astype("uint16")

    # All bands use NoData in this corner so dataset_mask() marks it invalid.
    raster[:, 0:4, 0:5] = RASTER_NODATA

    profile: dict[str, Any] = {
        "driver": "GTiff",
        "width": WIDTH,
        "height": HEIGHT,
        "count": 3,
        "dtype": "uint16",
        "crs": CRS,
        "transform": TRANSFORM,
        "nodata": RASTER_NODATA,
        "compress": "DEFLATE",
        "tiled": True,
        "blockxsize": 16,
        "blockysize": 16,
    }
    with rasterio.open(reference_path, "w", **profile) as dataset:
        dataset.write(raster)
        dataset.scales = (0.0001, 0.0001, 0.0001)
        dataset.offsets = (0.0, 0.0, 0.0)
        for band, description in enumerate(
            ("synthetic_red", "synthetic_green", "synthetic_blue"), start=1
        ):
            dataset.set_band_description(band, description)
            dataset.set_band_unit(band, "unitless")
            dataset.update_tags(band, synthetic="true", role=description)
        dataset.update_tags(
            source="deterministic synthetic test data",
            contains_real_observation="false",
        )

    water_mask = np.zeros((HEIGHT, WIDTH), dtype="uint8")
    water_mask[10:35, 15:50] = 1
    np.save(water_mask_path, water_mask, allow_pickle=False)

    aircraft_payload = {
        "image_size": [WIDTH, HEIGHT],
        "coordinate_system": "normalized_0_1000_xyxy",
        "detections": [
            {"label": "aircraft", "bbox": [100, 100, 300, 300]},
            {"label": "aircraft", "bbox": [600, 400, 900, 800]},
        ],
    }
    aircraft_boxes_path.write_text(
        json.dumps(aircraft_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    metadata = {
        "description": "Deterministic synthetic data for automated tests",
        "contains_real_observation": False,
        "reference": reference_path.name,
        "water_mask": water_mask_path.name,
        "aircraft_boxes": aircraft_boxes_path.name,
        "grid": {
            "crs": CRS,
            "transform": list(TRANSFORM),
            "width": WIDTH,
            "height": HEIGHT,
            "resolution": [10.0, 10.0],
            "nodata": RASTER_NODATA,
        },
        "mask_values": {"background": 0, "target": 1, "nodata": 255},
    }
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return {
        "reference": reference_path,
        "water_mask": water_mask_path,
        "aircraft_boxes": aircraft_boxes_path,
        "metadata": metadata_path,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/dummy"),
        help="Directory for generated dummy files (default: data/dummy)",
    )
    args = parser.parse_args()

    files = create_dummy_data(args.output)
    for name, path in files.items():
        print(f"{name}: {path}")


if __name__ == "__main__":
    main()
