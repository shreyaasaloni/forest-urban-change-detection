
from pathlib import Path

import numpy as np
import rasterio
import matplotlib.pyplot as plt


# Find the main project folder
ROOT = Path(__file__).resolve().parents[2]

# Input satellite images
DATA_FOLDER = ROOT / "data" / "processed"

YEAR_FILES = {
    2020: DATA_FOLDER / "s2_2020_processed.tif",
    2025: DATA_FOLDER / "s2_2025_processed.tif"
}

# Output folders
OUTPUT_FOLDER = ROOT / "outputs" / "ndvi_ndbi"
MAP_FOLDER = OUTPUT_FOLDER / "maps"
RASTER_FOLDER = OUTPUT_FOLDER / "rasters"


def load_bands(file_path):

    print(f"Reading: {file_path.name}")

    with rasterio.open(file_path) as src:

        if src.count < 5:
            raise ValueError(
                f"{file_path.name} must contain at least 5 bands."
            )

        # Band order: 1=B2, 2=B3, 3=B4, 4=B8, 5=B11
        red = src.read(3, masked=True).astype("float32").filled(np.nan)
        nir = src.read(4, masked=True).astype("float32").filled(np.nan)
        swir = src.read(5, masked=True).astype("float32").filled(np.nan)

        profile = src.profile.copy()

    return red, nir, swir, profile


def calculate_ndvi(nir, red):

    denominator = nir + red

    return np.divide(
        nir - red,
        denominator,
        out=np.full(nir.shape, np.nan, dtype=np.float32),
        where=(
            np.isfinite(nir)
            & np.isfinite(red)
            & (denominator != 0)
        )
    )


def calculate_ndbi(swir, nir):

    denominator = swir + nir

    return np.divide(
        swir - nir,
        denominator,
        out=np.full(swir.shape, np.nan, dtype=np.float32),
        where=(
            np.isfinite(swir)
            & np.isfinite(nir)
            & (denominator != 0)
        )
    )


def save_raster(data, profile, output_path):

    output_path.parent.mkdir(parents=True, exist_ok=True)

    output_profile = profile.copy()
    output_profile.update(
        driver="GTiff",
        count=1,
        dtype="float32",
        nodata=-9999,
        compress="deflate"
    )

    output_data = np.where(
        np.isfinite(data),
        data,
        -9999
    ).astype("float32")

    with rasterio.open(output_path, "w", **output_profile) as dst:
        dst.write(output_data, 1)

    print(f"Saved raster: {output_path.name}")


def generate_map(data, title, color_map, output_path,
                 vmin=-1, vmax=1):

    output_path.parent.mkdir(parents=True, exist_ok=True)

    plt.figure(figsize=(9, 7))

    image = plt.imshow(
        data,
        cmap=color_map,
        vmin=vmin,
        vmax=vmax
    )

    plt.colorbar(image, label="Index Value")
    plt.title(title)
    plt.axis("off")
    plt.tight_layout()

    plt.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close()

    print(f"Saved map: {output_path.name}")


def main():

    results = {}
    reference_profile = None

    # Process both years
    for year, file_path in YEAR_FILES.items():

        if not file_path.exists():
            raise FileNotFoundError(
                f"Satellite image not found: {file_path}"
            )

        print(f"\nProcessing {year}...")

        red, nir, swir, profile = load_bands(file_path)

        if reference_profile is None:
            reference_profile = profile.copy()

        else:
            if (
                profile["crs"] != reference_profile["crs"]
                or profile["transform"] != reference_profile["transform"]
                or profile["width"] != reference_profile["width"]
                or profile["height"] != reference_profile["height"]
            ):
                raise ValueError(
                    "The two yearly images are not aligned."
                )

        ndvi = calculate_ndvi(nir, red)
        ndbi = calculate_ndbi(swir, nir)

        results[year] = {
            "ndvi": ndvi,
            "ndbi": ndbi
        }

        # Save individual index rasters
        save_raster(
            ndvi, profile,
            RASTER_FOLDER / f"ndvi_{year}.tif"
        )

        save_raster(
            ndbi, profile,
            RASTER_FOLDER / f"ndbi_{year}.tif"
        )

        # Save individual index maps
        generate_map(
            ndvi,
            f"NDVI - {year}",
            "RdYlGn",
            MAP_FOLDER / f"ndvi_{year}.png"
        )

        generate_map(
            ndbi,
            f"NDBI - {year}",
            "RdYlBu_r",
            MAP_FOLDER / f"ndbi_{year}.png"
        )

    # Calculate changes: 2025 minus 2020
    ndvi_change = (
        results[2025]["ndvi"] - results[2020]["ndvi"]
    )

    ndbi_change = (
        results[2025]["ndbi"] - results[2020]["ndbi"]
    )

    # Save change rasters
    save_raster(
        ndvi_change,
        reference_profile,
        RASTER_FOLDER / "ndvi_change_2025_2020.tif"
    )

    save_raster(
        ndbi_change,
        reference_profile,
        RASTER_FOLDER / "ndbi_change_2025_2020.tif"
    )

    # Save change maps (difference can range from -2 to +2)
    generate_map(
        ndvi_change,
        "NDVI Change (2025 - 2020)",
        "RdYlGn",
        MAP_FOLDER / "ndvi_change.png",
        vmin=-2,
        vmax=2
    )

    generate_map(
        ndbi_change,
        "NDBI Change (2025 - 2020)",
        "RdYlBu_r",
        MAP_FOLDER / "ndbi_change.png",
        vmin=-2,
        vmax=2
    )

    print("\nChange analysis completed.")

    print("Mean NDVI change:", np.nanmean(ndvi_change))
    print("Mean NDBI change:", np.nanmean(ndbi_change))

    print("\nAll NDVI and NDBI processing completed!")


if __name__ == "__main__":
    main()
