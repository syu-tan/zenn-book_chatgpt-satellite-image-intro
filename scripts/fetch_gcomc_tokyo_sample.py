"""Download and prepare the GCOM-C/SGLI sample used by the book.

The public JASMES sample is an official JAXA Level-1B map-projected scene.
It contains Tokyo in Area 11 (30--40 N, 135--145 E).  This script downloads
the VN03/VN05/VN08/VN11 radiance bands and geometry file, crops them to the
Nakano--Haneda study area, converts TOA radiance to TOA reflectance, and
creates RGB, NDVI, land/water, quality, GeoTIFF, PNG and JSON teaching files.

It also retrieves the same date and area from the current JAXA Earth API
Level-3 daily NDVI collection.  The two NDVI products are not interchangeable:
the Level-1B example is a 250 m teaching calculation from TOA reflectance,
whereas the Level-3 product is the official 1/24-degree daily product.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import rasterio
import requests
from PIL import Image
from rasterio.crs import CRS
from rasterio.transform import from_bounds
from rasterio.windows import Window, bounds as window_bounds, from_bounds as window_from_bounds


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BBOX = (139.60, 35.52, 139.82, 35.78)
DEFAULT_OUTPUT = PROJECT_ROOT / "sample/gcomc_tokyo_nakano_haneda"
DEFAULT_CACHE = PROJECT_ROOT / "data/raw/gcomc_jasmes_source"
GRANULE_ID = "GC1SG1_201812190129005300_1BMG_VNRDQ_1001"
ACQUIRED_AT = "2018-12-19T01:29:00Z"
SOURCE_AREA = 11
SOURCE_CRS = CRS.from_epsg(4326)
FLOAT_NODATA = -9999.0
JAXA_CREDIT = "© JAXA"

JASMES_SAMPLE_BASE = "https://www.eorc.jaxa.jp/JASMES/docs/sample_v2/L1B/VNR"
JASMES_SPEC_URL = "https://www.eorc.jaxa.jp/JASMES/docs/about_sglinrt_j.html"
JASMES_GUIDE_URL = "https://www.eorc.jaxa.jp/JASMES/userguide/guide_sglinrt_j.html"
JAXA_EARTH_API_DOCS = "https://data.earth.jaxa.jp/api/python/v0.1.6/api-reference/"
JAXA_DATA_POLICY = "https://earth.jaxa.jp/en/data/policy/"

L3_COLLECTION = "JAXA.G-Portal_GCOM-C.SGLI_standard.L3-NDVI.daytime.v3_global_daily"
L3_COLLECTION_URL = (
    "https://s3.ap-northeast-1.wasabisys.com/je-pds/cog/v1/"
    f"{L3_COLLECTION}/collection.json"
)
L3_ITEM_URL = (
    "https://s3.ap-northeast-1.wasabisys.com/je-pds/cog/v1/"
    f"{L3_COLLECTION}/2018-12/19/1/E090.00-E180.00/N00.00-N90.00.json"
)
L3_ASSET_URL = (
    "https://s3.ap-northeast-1.wasabisys.com/je-pds/cog/v1/"
    f"{L3_COLLECTION}/2018-12/19/1/E090.00-E180.00/"
    "E090.00-N00.00-E180.00-N90.00-NDVI.tiff"
)


@dataclass(frozen=True)
class SourceFile:
    key: str
    filename: str
    expected_size: int
    role: str

    @property
    def url(self) -> str:
        return f"{JASMES_SAMPLE_BASE}/{self.filename}"


SOURCE_FILES = (
    SourceFile(
        "VN03",
        f"{GRANULE_ID}_Lt_VN03_{SOURCE_AREA:02d}.nc",
        17_868_535,
        "blue TOA radiance (443 nm)",
    ),
    SourceFile(
        "VN05",
        f"{GRANULE_ID}_Lt_VN05_{SOURCE_AREA:02d}.nc",
        18_584_732,
        "green TOA radiance (530 nm)",
    ),
    SourceFile(
        "VN08",
        f"{GRANULE_ID}_Lt_VN08_{SOURCE_AREA:02d}.nc",
        19_401_590,
        "red TOA radiance (673.5 nm)",
    ),
    SourceFile(
        "VN11",
        f"{GRANULE_ID}_Lt_VN11_{SOURCE_AREA:02d}.nc",
        17_794_154,
        "near-infrared TOA radiance (868.5 nm)",
    ),
    SourceFile(
        "GEOT",
        f"{GRANULE_ID}_GEOT_{SOURCE_AREA:02d}.nc",
        9_441_290,
        "observation geometry and quality flags",
    ),
)


OUTPUT_NAMES = {
    "VN03": "gcomc_vn03_blue_toa_reflectance.tif",
    "VN05": "gcomc_vn05_green_toa_reflectance.tif",
    "VN08": "gcomc_vn08_red_toa_reflectance.tif",
    "VN11": "gcomc_vn11_nir_toa_reflectance.tif",
}


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def package_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "not-installed"


def write_json(path: Path, payload: Any) -> None:
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def download_file(
    source: SourceFile,
    cache_dir: Path,
    session: requests.Session,
    *,
    force: bool = False,
    offline: bool = False,
) -> Path:
    """Download one official sample atomically and validate its byte size."""

    cache_dir.mkdir(parents=True, exist_ok=True)
    destination = cache_dir / source.filename
    if destination.exists() and not force:
        actual_size = destination.stat().st_size
        if actual_size != source.expected_size:
            raise ValueError(
                f"Cached file has unexpected size: {destination} "
                f"({actual_size:,} != {source.expected_size:,} bytes)"
            )
        return destination

    if offline:
        raise FileNotFoundError(
            f"Offline mode requires the source cache: {destination}"
        )

    temporary = destination.with_suffix(destination.suffix + ".part")
    if temporary.exists():
        temporary.unlink()

    print(f"Downloading {source.key}: {source.url}")
    with session.get(source.url, stream=True, timeout=(30, 180)) as response:
        response.raise_for_status()
        with temporary.open("wb") as stream:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    stream.write(chunk)

    actual_size = temporary.stat().st_size
    if actual_size != source.expected_size:
        temporary.unlink(missing_ok=True)
        raise ValueError(
            f"Downloaded file has unexpected size: {source.filename} "
            f"({actual_size:,} != {source.expected_size:,} bytes)"
        )
    os.replace(temporary, destination)
    return destination


def crop_window(transform: rasterio.Affine, bbox: Iterable[float]) -> Window:
    west, south, east, north = tuple(float(value) for value in bbox)
    window = window_from_bounds(west, south, east, north, transform=transform)
    return window.round_offsets().round_lengths()


def prefixed_tag(tags: dict[str, str], variable: str, name: str) -> str:
    key = f"{variable}#{name}"
    if key not in tags:
        raise KeyError(f"Required NetCDF metadata is missing: {key}")
    return tags[key]


def earth_sun_distance_au(acquired_at: str) -> float:
    """Approximate Earth-Sun distance in astronomical units for the date."""

    timestamp = datetime.fromisoformat(acquired_at.replace("Z", "+00:00"))
    day_of_year = timestamp.timetuple().tm_yday
    gamma = 2.0 * math.pi / 365.0 * (day_of_year - 1)
    return 1.00014 - 0.01671 * math.cos(gamma) - 0.00014 * math.cos(2 * gamma)


def radiance_to_toa_reflectance(
    radiance: np.ndarray,
    solar_zenith_degrees: np.ndarray,
    solar_irradiance: float,
    earth_sun_distance: float,
    valid: np.ndarray,
) -> np.ndarray:
    """Convert spectral TOA radiance to unitless TOA reflectance."""

    result = np.full(radiance.shape, np.nan, dtype="float32")
    cosine = np.cos(np.deg2rad(solar_zenith_degrees.astype("float64")))
    usable = valid & np.isfinite(radiance) & np.isfinite(cosine) & (cosine > 0)
    result[usable] = (
        math.pi
        * radiance[usable].astype("float64")
        * earth_sun_distance**2
        / (solar_irradiance * cosine[usable])
    ).astype("float32")
    return result


def read_geometry(
    geot_path: Path,
    bbox: tuple[float, float, float, float],
) -> tuple[dict[str, np.ndarray], rasterio.Affine, Window]:
    variables = ("Solar_zenith", "QA_flag", "Land_water_flag")
    arrays: dict[str, np.ndarray] = {}
    transform: rasterio.Affine | None = None
    window: Window | None = None

    for variable in variables:
        dataset_name = f'netcdf:"{geot_path}":{variable}'
        with rasterio.open(dataset_name) as src:
            current_window = crop_window(src.transform, bbox)
            if window is None:
                window = current_window
                transform = src.window_transform(current_window)
            elif current_window != window:
                raise ValueError(f"Geometry variables use different grids: {variable}")
            arrays[variable] = src.read(window=current_window)[0]
            tags = src.tags(1)
            if variable == "Solar_zenith":
                scale = float(tags["scale_factor"])
                offset = float(tags["add_offset"])
                valid = (
                    (arrays[variable] >= int(tags["Minimum_valid_DN"]))
                    & (arrays[variable] <= int(tags["Maximum_valid_DN"]))
                )
                scaled = arrays[variable].astype("float32") * scale + offset
                scaled[~valid] = np.nan
                arrays[variable] = scaled

    if transform is None or window is None:
        raise RuntimeError("No geometry variables were read")
    return arrays, transform, window


def read_band_reflectance(
    path: Path,
    band: str,
    bbox: tuple[float, float, float, float],
    solar_zenith: np.ndarray,
    earth_sun_distance: float,
) -> tuple[np.ndarray, np.ndarray, rasterio.Affine, dict[str, Any]]:
    variable = f"Lt_{band}"
    with rasterio.open(path) as src:
        window = crop_window(src.transform, bbox)
        transform = src.window_transform(window)
        dn = src.read(window=window)[0]
        tags = src.tags()
        minimum_dn = int(prefixed_tag(tags, variable, "Minimum_valid_DN"))
        maximum_dn = int(prefixed_tag(tags, variable, "Maximum_valid_DN"))
        scale = float(prefixed_tag(tags, variable, "scale_factor"))
        offset = float(prefixed_tag(tags, variable, "add_offset"))
        irradiance = float(
            prefixed_tag(tags, variable, "Band_weighted_TOA_solar_irradiance")
        )
        valid = (dn >= minimum_dn) & (dn <= maximum_dn)
        radiance = dn.astype("float32") * scale + offset
        reflectance = radiance_to_toa_reflectance(
            radiance,
            solar_zenith,
            irradiance,
            earth_sun_distance,
            valid,
        )
        metadata = {
            "band": band,
            "center_wavelength_nm": float(
                prefixed_tag(tags, variable, "Center_wavelength")
            ),
            "spatial_resolution_m": float(
                prefixed_tag(tags, variable, "Spatial_resolution")
            ),
            "source_unit": prefixed_tag(tags, variable, "Unit"),
            "source_scale_factor": scale,
            "source_add_offset": offset,
            "source_valid_dn": [minimum_dn, maximum_dn],
            "toa_solar_irradiance_w_m2_um": irradiance,
            "output_quantity": "top-of-atmosphere reflectance",
            "output_unit": "1",
            "valid_pixel_count": int(np.count_nonzero(valid)),
        }
    return reflectance, valid, transform, metadata


def geotiff_profile(
    shape: tuple[int, int],
    transform: rasterio.Affine,
    dtype: str,
    nodata: int | float,
    *,
    count: int = 1,
) -> dict[str, Any]:
    profile: dict[str, Any] = {
        "driver": "GTiff",
        "height": shape[0],
        "width": shape[1],
        "count": count,
        "dtype": dtype,
        "crs": SOURCE_CRS,
        "transform": transform,
        "nodata": nodata,
        "compress": "DEFLATE",
        "tiled": True,
        "blockxsize": 256,
        "blockysize": 256,
    }
    if dtype.startswith("float"):
        profile["predictor"] = 3
    else:
        profile["predictor"] = 2
    return profile


def write_float_geotiff(
    path: Path,
    values: np.ndarray,
    transform: rasterio.Affine,
    description: str,
    tags: dict[str, Any],
) -> None:
    stored = np.where(np.isfinite(values), values, FLOAT_NODATA).astype("float32")
    valid = np.isfinite(values)
    with rasterio.open(
        path,
        "w",
        **geotiff_profile(values.shape, transform, "float32", FLOAT_NODATA),
    ) as dst:
        dst.write(stored, 1)
        dst.write_mask(valid.astype("uint8") * 255)
        dst.set_band_description(1, description)
        dst.set_band_unit(1, "1")
        dst.update_tags(**{key: str(value) for key, value in tags.items()})


def write_uint8_geotiff(
    path: Path,
    values: np.ndarray,
    transform: rasterio.Affine,
    description: str,
    tags: dict[str, Any],
    *,
    nodata: int = 255,
) -> None:
    with rasterio.open(
        path,
        "w",
        **geotiff_profile(values.shape, transform, "uint8", nodata),
    ) as dst:
        dst.write(values.astype("uint8"), 1)
        dst.set_band_description(1, description)
        dst.update_tags(**{key: str(value) for key, value in tags.items()})


def stretch_channel(
    values: np.ndarray,
    valid: np.ndarray,
    lower_percentile: float = 2.0,
    upper_percentile: float = 98.0,
) -> tuple[np.ndarray, dict[str, float]]:
    sample = values[valid & np.isfinite(values)]
    if sample.size == 0:
        raise ValueError("No valid pixels are available for RGB stretching")
    low, high = np.percentile(sample, [lower_percentile, upper_percentile])
    if high <= low:
        raise ValueError("RGB stretch limits are not distinct")
    stretched = np.clip((values - low) / (high - low), 0.0, 1.0)
    stretched[~valid] = 0.0
    return stretched.astype("float32"), {
        "lower_percentile": lower_percentile,
        "upper_percentile": upper_percentile,
        "low_reflectance": float(low),
        "high_reflectance": float(high),
    }


def write_rgb(
    output_dir: Path,
    reflectance: dict[str, np.ndarray],
    valid: np.ndarray,
    transform: rasterio.Affine,
) -> dict[str, dict[str, float]]:
    channels: list[np.ndarray] = []
    stretch: dict[str, dict[str, float]] = {}
    for display_name, band in (("red", "VN08"), ("green", "VN05"), ("blue", "VN03")):
        channel, limits = stretch_channel(reflectance[band], valid)
        channels.append(channel)
        stretch[display_name] = {"source_band": band, **limits}

    rgb_uint8 = np.rint(np.dstack(channels) * 255.0).astype("uint8")
    rgb_uint8[~valid] = 0
    Image.fromarray(rgb_uint8, mode="RGB").save(output_dir / "gcomc_rgb.png")

    profile = geotiff_profile(
        valid.shape,
        transform,
        "uint8",
        0,
        count=3,
    )
    with rasterio.open(output_dir / "gcomc_rgb.tif", "w", **profile) as dst:
        dst.write(np.moveaxis(rgb_uint8, 2, 0))
        dst.write_mask(valid.astype("uint8") * 255)
        for index, description in enumerate(("Red: VN08", "Green: VN05", "Blue: VN03"), 1):
            dst.set_band_description(index, description)
        dst.colorinterp = (
            rasterio.enums.ColorInterp.red,
            rasterio.enums.ColorInterp.green,
            rasterio.enums.ColorInterp.blue,
        )
        dst.update_tags(
            purpose="display-only natural-color composite",
            band_assignment="R=VN08,G=VN05,B=VN03",
            warning="Do not use stretched RGB values for NDVI",
        )
    return stretch


def write_colored_png(
    path: Path,
    values: np.ndarray,
    valid: np.ndarray,
    *,
    cmap_name: str,
    vmin: float,
    vmax: float,
) -> None:
    normalized = np.clip((values - vmin) / (vmax - vmin), 0.0, 1.0)
    rgba = np.rint(plt.get_cmap(cmap_name)(normalized) * 255.0).astype("uint8")
    rgba[..., 3] = np.where(valid, 255, 0).astype("uint8")
    Image.fromarray(rgba, mode="RGBA").save(path)


def write_legend_preview(
    path: Path,
    values: np.ndarray,
    *,
    title: str,
    label: str,
    cmap: str,
    vmin: float,
    vmax: float,
) -> None:
    fig, ax = plt.subplots(figsize=(8, 8))
    image = ax.imshow(values, cmap=cmap, vmin=vmin, vmax=vmax)
    ax.set_title(title)
    ax.set_axis_off()
    fig.colorbar(image, ax=ax, label=label, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def array_statistics(values: np.ndarray, valid: np.ndarray) -> dict[str, Any]:
    sample = values[valid & np.isfinite(values)].astype("float64")
    if sample.size == 0:
        return {"count": 0}
    return {
        "count": int(sample.size),
        "mean": float(np.mean(sample)),
        "standard_deviation": float(np.std(sample)),
        "minimum": float(np.min(sample)),
        "percentile_25": float(np.percentile(sample, 25)),
        "median": float(np.median(sample)),
        "percentile_75": float(np.percentile(sample, 75)),
        "maximum": float(np.max(sample)),
    }


def bounds_list(transform: rasterio.Affine, shape: tuple[int, int]) -> list[float]:
    west, south, east, north = window_bounds(
        Window(0, 0, shape[1], shape[0]), transform
    )
    return [float(west), float(south), float(east), float(north)]


def write_study_area_geojson(output_dir: Path, bbox: list[float]) -> None:
    west, south, east, north = bbox
    payload = {
        "type": "FeatureCollection",
        "name": "GCOM-C Tokyo Nakano to Haneda study area",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "id": "study-area",
                    "name_ja": "中野区から羽田空港を含む教材範囲",
                    "purpose": "GCOM-C RGB, NDVI and water-mask exercises",
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [west, south],
                        [east, south],
                        [east, north],
                        [west, north],
                        [west, south],
                    ]],
                },
            },
            {
                "type": "Feature",
                "properties": {"id": "nakano", "name_ja": "中野区役所（概略位置）"},
                "geometry": {"type": "Point", "coordinates": [139.6638, 35.7074]},
            },
            {
                "type": "Feature",
                "properties": {"id": "haneda", "name_ja": "羽田空港（概略位置）"},
                "geometry": {"type": "Point", "coordinates": [139.7798, 35.5494]},
            },
        ],
    }
    write_json(output_dir / "study_area.geojson", payload)


def fetch_jaxa_earth_l3_ndvi(
    output_dir: Path,
    bbox: tuple[float, float, float, float],
    session: requests.Session,
) -> dict[str, Any]:
    """Fetch the official daily L3 NDVI through jaxa-earth and save it."""

    try:
        from jaxa.earth import je
    except ImportError as exc:
        raise RuntimeError(
            "jaxa-earth is required unless --skip-earth-api is specified"
        ) from exc

    collection = (
        je.ImageCollection(collection=L3_COLLECTION, ssl_verify=True)
        .filter_date(["2018-12-19T00:00:00", "2018-12-19T23:59:59"])
        .filter_resolution(ppu=400)
        .filter_bounds(bbox=list(bbox))
        .select(band="NDVI")
        .get_images()
    )
    image = np.asarray(collection.raster.img)
    if image.ndim != 4 or image.shape[0] != 1 or image.shape[-1] != 1:
        raise ValueError(f"Unexpected JAXA Earth API raster shape: {image.shape}")
    ndvi = image[0, :, :, 0].astype("float32")
    valid = np.isfinite(ndvi) & (ndvi >= -1.0) & (ndvi <= 1.0)
    latlim = np.asarray(collection.raster.latlim)[0]
    lonlim = np.asarray(collection.raster.lonlim)[0]
    transform = from_bounds(
        float(lonlim[0]),
        float(latlim[0]),
        float(lonlim[1]),
        float(latlim[1]),
        ndvi.shape[1],
        ndvi.shape[0],
    )

    output_tif = output_dir / "jaxa_earth_api_l3_ndvi.tif"
    write_float_geotiff(
        output_tif,
        ndvi,
        transform,
        "JAXA GCOM-C/SGLI Level-3 daily NDVI",
        {
            "collection": L3_COLLECTION,
            "date": "2018-12-19",
            "source": "JAXA Earth API",
            "asset_url": L3_ASSET_URL,
            "spatial_resolution": "1/24 degree (API returned 40 pixels/degree)",
        },
    )
    write_colored_png(
        output_dir / "jaxa_earth_api_l3_ndvi.png",
        ndvi,
        valid,
        cmap_name="RdYlGn",
        vmin=-1.0,
        vmax=1.0,
    )

    collection_json = session.get(L3_COLLECTION_URL, timeout=(30, 120))
    collection_json.raise_for_status()
    collection_metadata = collection_json.json()
    item_json = session.get(L3_ITEM_URL, timeout=(30, 120))
    item_json.raise_for_status()
    item_metadata = item_json.json()
    metadata = {
        "credit": JAXA_CREDIT,
        "request": {
            "collection": L3_COLLECTION,
            "date": ["2018-12-19T00:00:00", "2018-12-19T23:59:59"],
            "bbox": list(bbox),
            "band": "NDVI",
            "requested_pixels_per_degree": 400,
        },
        "response": {
            "shape": list(ndvi.shape),
            "bounds": bounds_list(transform, ndvi.shape),
            "crs": "EPSG:4326",
            "returned_pixels_per_degree": float(collection.raster.ppu),
            "statistics": array_statistics(ndvi, valid),
        },
        "stac": {
            "collection_url": L3_COLLECTION_URL,
            "item_url": L3_ITEM_URL,
            "asset_url": L3_ASSET_URL,
            "collection_id": collection_metadata.get("id"),
            "title": collection_metadata.get("title"),
            "license": collection_metadata.get("license"),
            "citation": collection_metadata.get("sci:citation"),
            "doi": collection_metadata.get("sci:doi"),
            "item_id": item_metadata.get("id"),
            "item_datetime": item_metadata.get("properties", {}).get("datetime"),
        },
        "outputs": [
            "jaxa_earth_api_l3_ndvi.tif",
            "jaxa_earth_api_l3_ndvi.png",
        ],
        "notice": (
            "This official Level-3 daily product has different processing and "
            "resolution from the Level-1B TOA-reflectance teaching calculation."
        ),
    }
    write_json(output_dir / "jaxa_earth_api_l3_ndvi.json", metadata)
    write_json(
        output_dir / "gcomc_stac_search_result.json",
        {
            "type": "FeatureCollection",
            "numberMatched": 1,
            "numberReturned": 1,
            "query": metadata["request"],
            "features": [
                {
                    "type": "Feature",
                    "id": item_metadata.get("id"),
                    "collection": L3_COLLECTION,
                    "bbox": item_metadata.get("bbox"),
                    "geometry": item_metadata.get("geometry"),
                    "properties": {
                        "datetime": item_metadata.get("properties", {}).get("datetime"),
                        "jaxa:band": "NDVI",
                    },
                    "assets": {
                        "NDVI": {
                            "href": L3_ASSET_URL,
                            "type": "image/tiff; application=geotiff; profile=cloud-optimized",
                            "roles": ["data"],
                        }
                    },
                    "links": [
                        {"rel": "self", "href": L3_ITEM_URL},
                        {"rel": "collection", "href": L3_COLLECTION_URL},
                    ],
                }
            ],
        },
    )
    return metadata


def make_manifest(output_dir: Path, include_l3: bool) -> dict[str, Any]:
    chapter_files = {
        "chapter_1": [
            "gcomc_rgb.png",
            "gcomc_sample.json",
            "study_area.geojson",
        ],
        "chapter_2": [
            "gcomc_rgb.png",
            "gcomc_rgb.tif",
            *OUTPUT_NAMES.values(),
            "gcomc_ndvi.tif",
            "gcomc_ndvi.png",
            "gcomc_ndvi_legend.png",
            "gcomc_land_fraction.tif",
            "gcomc_water_mask_reference.tif",
            "gcomc_water_mask_reference.png",
            "gcomc_quality_mask.tif",
            "gcomc_ndvi_statistics.json",
        ],
        "chapter_3": [
            "gcomc_stac_search_result.json",
            "jaxa_earth_api_l3_ndvi.tif",
            "jaxa_earth_api_l3_ndvi.png",
            "jaxa_earth_api_l3_ndvi.json",
        ] if include_l3 else [],
        "chapter_4": [
            "gcomc_rgb.tif",
            *OUTPUT_NAMES.values(),
            "gcomc_solar_zenith.tif",
            "gcomc_quality_mask.tif",
            "gcomc_land_fraction.tif",
            "gcomc_water_mask_reference.tif",
            "gcomc_ndvi.tif",
            "gcomc_ndvi_statistics.json",
            "gcomc_sample.json",
        ],
    }
    files = []
    for path in sorted(output_dir.iterdir()):
        if path.is_file() and path.name != "sample_manifest.json":
            files.append(
                {
                    "path": path.name,
                    "bytes": path.stat().st_size,
                    "sha256": sha256_file(path),
                }
            )
    manifest = {
        "schema_version": "1.0",
        "dataset_id": "gcomc-sgli-tokyo-nakano-haneda-20181219",
        "credit": JAXA_CREDIT,
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "chapter_files": chapter_files,
        "limitations": [
            "GCOM-C/SGLI 250 m pixels cannot resolve individual aircraft.",
            "The water mask is derived from the JAXA Level-1B land-percentage flag; it is not an AI prediction.",
            "The Level-1B NDVI is computed from TOA reflectance and is not atmospherically corrected surface NDVI.",
        ],
        "files": files,
    }
    write_json(output_dir / "sample_manifest.json", manifest)
    return manifest


def prepare_sample(
    output_dir: Path,
    cache_dir: Path,
    bbox: tuple[float, float, float, float],
    *,
    force_download: bool = False,
    offline: bool = False,
    skip_earth_api: bool = False,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update(
        {"User-Agent": "zenn-gcomc-book-sample/1.0 (+educational reproducibility)"}
    )

    source_paths = {
        source.key: download_file(
            source,
            cache_dir,
            session,
            force=force_download,
            offline=offline,
        )
        for source in SOURCE_FILES
    }

    geometry, transform, source_window = read_geometry(source_paths["GEOT"], bbox)
    solar_zenith = geometry["Solar_zenith"]
    qa_flag = geometry["QA_flag"]
    land_fraction = geometry["Land_water_flag"].astype("uint8")
    geometry_valid = np.isfinite(solar_zenith)
    channel_integrity = (qa_flag & 1) == 1
    earth_sun_distance = earth_sun_distance_au(ACQUIRED_AT)

    reflectance: dict[str, np.ndarray] = {}
    band_valid: dict[str, np.ndarray] = {}
    band_metadata: dict[str, Any] = {}
    for band in ("VN03", "VN05", "VN08", "VN11"):
        values, valid, band_transform, metadata = read_band_reflectance(
            source_paths[band],
            band,
            bbox,
            solar_zenith,
            earth_sun_distance,
        )
        if not band_transform.almost_equals(transform):
            raise ValueError(f"Band grid does not match GEOT grid: {band}")
        reflectance[band] = values
        band_valid[band] = valid
        band_metadata[band] = metadata

    common_valid = geometry_valid & channel_integrity
    for valid in band_valid.values():
        common_valid &= valid
    for band in reflectance:
        reflectance[band][~common_valid] = np.nan

    grid_bounds = bounds_list(transform, solar_zenith.shape)
    common_tags = {
        "source_granule": GRANULE_ID,
        "source_area": SOURCE_AREA,
        "acquired_at": ACQUIRED_AT,
        "bbox": json.dumps(grid_bounds),
        "source_provider": "Japan Aerospace Exploration Agency (JAXA)",
        "processing_level": "derived from Level-1B TOA radiance",
    }
    for band, filename in OUTPUT_NAMES.items():
        write_float_geotiff(
            output_dir / filename,
            reflectance[band],
            transform,
            f"GCOM-C/SGLI {band} top-of-atmosphere reflectance",
            {
                **common_tags,
                "band": band,
                "formula": "pi * radiance * earth_sun_distance_au^2 / (solar_irradiance * cos(solar_zenith))",
            },
        )

    write_float_geotiff(
        output_dir / "gcomc_solar_zenith.tif",
        solar_zenith,
        transform,
        "GCOM-C/SGLI solar zenith angle",
        {**common_tags, "unit": "degree"},
    )
    quality_mask = common_valid.astype("uint8")
    write_uint8_geotiff(
        output_dir / "gcomc_quality_mask.tif",
        quality_mask,
        transform,
        "Valid radiometry, geometry, and channel-integrity mask",
        {
            **common_tags,
            "classes": "0=invalid,1=valid,255=nodata",
            "cloud_mask": "not included",
        },
    )

    land_valid = (land_fraction <= 100) & common_valid
    stored_land_fraction = land_fraction.copy()
    stored_land_fraction[~land_valid] = 255
    write_uint8_geotiff(
        output_dir / "gcomc_land_fraction.tif",
        stored_land_fraction,
        transform,
        "JAXA Level-1B land percentage",
        {
            **common_tags,
            "classes": "0=water,100=land,1-99=mixed land percentage,255=nodata",
        },
    )
    water_mask = np.full(land_fraction.shape, 255, dtype="uint8")
    water_mask[land_valid] = (land_fraction[land_valid] <= 50).astype("uint8")
    write_uint8_geotiff(
        output_dir / "gcomc_water_mask_reference.tif",
        water_mask,
        transform,
        "Reference water mask derived from JAXA land percentage",
        {
            **common_tags,
            "classes": "0=non-water,1=water,255=nodata",
            "threshold": "water when Level-1B land percentage <= 50",
            "warning": "reference data, not an AI prediction",
        },
    )
    water_rgba = np.zeros((*water_mask.shape, 4), dtype="uint8")
    water_rgba[water_mask == 0] = (210, 180, 140, 255)
    water_rgba[water_mask == 1] = (0, 150, 255, 255)
    Image.fromarray(water_rgba, mode="RGBA").save(
        output_dir / "gcomc_water_mask_reference.png"
    )

    rgb_stretch = write_rgb(output_dir, reflectance, common_valid, transform)

    red = reflectance["VN08"]
    nir = reflectance["VN11"]
    denominator = nir + red
    ndvi_valid = common_valid & np.isfinite(denominator) & (np.abs(denominator) > 1e-6)
    ndvi = np.full(red.shape, np.nan, dtype="float32")
    ndvi[ndvi_valid] = (nir[ndvi_valid] - red[ndvi_valid]) / denominator[ndvi_valid]
    ndvi_valid &= (ndvi >= -1.0) & (ndvi <= 1.0)
    ndvi[~ndvi_valid] = np.nan
    write_float_geotiff(
        output_dir / "gcomc_ndvi.tif",
        ndvi,
        transform,
        "NDVI from GCOM-C/SGLI VN11 and VN08 TOA reflectance",
        {
            **common_tags,
            "formula": "(VN11_TOA_reflectance-VN08_TOA_reflectance)/(VN11_TOA_reflectance+VN08_TOA_reflectance)",
            "red_band": "VN08",
            "nir_band": "VN11",
            "atmospheric_correction": "none",
        },
    )
    write_colored_png(
        output_dir / "gcomc_ndvi.png",
        ndvi,
        ndvi_valid,
        cmap_name="RdYlGn",
        vmin=-1.0,
        vmax=1.0,
    )
    write_legend_preview(
        output_dir / "gcomc_ndvi_legend.png",
        ndvi,
        title="GCOM-C/SGLI NDVI: Tokyo (Nakano to Haneda)",
        label="NDVI",
        cmap="RdYlGn",
        vmin=-1.0,
        vmax=1.0,
    )
    ndvi_stats = {
        "dataset_id": "gcomc-sgli-l1b-toa-ndvi-tokyo-20181219",
        "formula": "(VN11 - VN08) / (VN11 + VN08)",
        "input_quantity": "top-of-atmosphere reflectance",
        "statistics": array_statistics(ndvi, ndvi_valid),
        "water_pixel_count_reference": int(np.count_nonzero(water_mask == 1)),
        "non_water_pixel_count_reference": int(np.count_nonzero(water_mask == 0)),
        "valid_fraction": float(np.mean(ndvi_valid)),
    }
    write_json(output_dir / "gcomc_ndvi_statistics.json", ndvi_stats)
    write_study_area_geojson(output_dir, grid_bounds)

    source_metadata = []
    for source in SOURCE_FILES:
        source_path = source_paths[source.key]
        source_metadata.append(
            {
                "key": source.key,
                "role": source.role,
                "filename": source.filename,
                "url": source.url,
                "bytes": source_path.stat().st_size,
                "sha256": sha256_file(source_path),
            }
        )
    sample_metadata = {
        "schema_version": "1.0",
        "dataset_id": "gcomc-sgli-tokyo-nakano-haneda-20181219",
        "title_ja": "GCOM-C/SGLI 東京・中野区〜羽田空港 教材データ",
        "provider": "Japan Aerospace Exploration Agency (JAXA)",
        "credit": JAXA_CREDIT,
        "satellite": "GCOM-C (SHIKISAI)",
        "sensor": "SGLI",
        "granule_id": GRANULE_ID,
        "acquired_at": ACQUIRED_AT,
        "source_product": "JASMES public Level-1B map-projected sample, Area 11",
        "grid": {
            "crs": "EPSG:4326",
            "bbox": grid_bounds,
            "requested_bbox": list(bbox),
            "width": int(solar_zenith.shape[1]),
            "height": int(solar_zenith.shape[0]),
            "pixel_size_degrees": [float(transform.a), float(-transform.e)],
            "nominal_spatial_resolution_m": 250,
            "transform": list(transform)[:6],
            "source_window": {
                "column_offset": int(source_window.col_off),
                "row_offset": int(source_window.row_off),
                "width": int(source_window.width),
                "height": int(source_window.height),
            },
        },
        "bands": band_metadata,
        "processing": {
            "earth_sun_distance_au": earth_sun_distance,
            "radiance_to_toa_reflectance": "rho = pi * L * d^2 / (E0 * cos(solar_zenith))",
            "rgb_band_assignment": "R=VN08, G=VN05, B=VN03",
            "rgb_stretch": rgb_stretch,
            "ndvi": "(VN11_TOA_reflectance - VN08_TOA_reflectance) / (VN11_TOA_reflectance + VN08_TOA_reflectance)",
            "quality_mask": "all four bands valid AND solar geometry valid AND QA bit 0 channel integrity = 1",
            "cloud_mask": "not available in this Level-1B sample workflow",
            "water_reference": "land percentage <= 50",
        },
        "sources": source_metadata,
        "documentation": {
            "sample_specification": JASMES_SPEC_URL,
            "jasmes_user_guide": JASMES_GUIDE_URL,
            "jaxa_earth_api": JAXA_EARTH_API_DOCS,
            "jaxa_data_policy": JAXA_DATA_POLICY,
        },
        "software": {
            "python": sys.version.split()[0],
            "numpy": package_version("numpy"),
            "rasterio": package_version("rasterio"),
            "requests": package_version("requests"),
            "pillow": package_version("pillow"),
            "jaxa-earth": package_version("jaxa-earth"),
        },
        "limitations": [
            "NDVI is derived from TOA reflectance without atmospheric correction.",
            "The integrity mask is not a cloud mask.",
            "At 250 m nominal resolution, individual aircraft are below the resolvable scale.",
        ],
    }
    write_json(output_dir / "gcomc_sample.json", sample_metadata)

    l3_metadata = None
    if not skip_earth_api and not offline:
        l3_metadata = fetch_jaxa_earth_l3_ndvi(output_dir, bbox, session)
    elif skip_earth_api:
        print("Skipping JAXA Earth API Level-3 NDVI (--skip-earth-api).")
    elif offline:
        print("Skipping JAXA Earth API Level-3 NDVI in offline mode.")

    manifest = make_manifest(output_dir, include_l3=l3_metadata is not None)
    print(f"Prepared {len(manifest['files']) + 1} files in {output_dir}")
    return {
        "sample": sample_metadata,
        "ndvi": ndvi_stats,
        "l3": l3_metadata,
        "manifest": manifest,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Generated sample directory (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=DEFAULT_CACHE,
        help=f"Raw NetCDF cache directory (default: {DEFAULT_CACHE})",
    )
    parser.add_argument(
        "--bbox",
        type=float,
        nargs=4,
        metavar=("WEST", "SOUTH", "EAST", "NORTH"),
        default=DEFAULT_BBOX,
        help="EPSG:4326 bounding box",
    )
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="Download source NetCDF files again even when cached",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use cached Level-1B files and do not call the JAXA Earth API",
    )
    parser.add_argument(
        "--skip-earth-api",
        action="store_true",
        help="Prepare Level-1B products only",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    bbox = tuple(args.bbox)
    west, south, east, north = bbox
    if not (west < east and south < north):
        raise ValueError(f"Invalid bbox: {bbox}")
    prepare_sample(
        args.output_dir,
        args.cache_dir,
        bbox,
        force_download=args.force_download,
        offline=args.offline,
        skip_earth_api=args.skip_earth_api,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
