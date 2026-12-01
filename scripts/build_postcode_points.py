"""Build the integration's postcode table from ABS Postal Areas (by hand: Postal Areas change every 5 years).

Reads the ABS ASGS Postal Areas (POA) shapefile zip (GDA2020, degrees) and writes
custom_components/energy_tariff_assistant/data/postcodes.json: per 4-digit postcode a representative point
(guaranteed inside the area, unlike a centroid) and the area's bounding box, to 3 decimals (~100 m):

    {"format": "eta_postcode_points", "version": 1, "source": ..., "licence": ...,
     "postcodes": {"2580": [lat, lon, south, west, north, east], ...}}

Non-spatial codes (9494 No usual address, 9797 Migratory, ZZZZ) and empty geometries are skipped.

Data: Australian Bureau of Statistics, Australian Statistical Geography Standard (ASGS), Postal Areas, CC BY 4.0.
Needs `pyshp` and `shapely` (the workflow installs them; the integration itself needs neither).
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import sys
import urllib.request
import zipfile

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT = REPO_ROOT / "custom_components" / "energy_tariff_assistant" / "data" / "postcodes.json"
DEFAULT_URL = (
    "https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs-edition-3/"
    "jul2021-jun2026/access-and-downloads/digital-boundary-files/POA_2021_AUST_GDA2020_SHP.zip"
)
NOT_PLACES = {"9494", "9797"}  # No usual address, Migratory - Offshore - Shipping
LICENCE = ("Based on Australian Bureau of Statistics data: ASGS Postal Areas, licensed under CC BY 4.0 "
           "(https://creativecommons.org/licenses/by/4.0/)")


def points(shapes_and_codes) -> dict[str, list[float]]:
    """(geometry, code) pairs -> {code: [lat, lon, south, west, north, east]} (pure apart from shapely)."""
    out: dict[str, list[float]] = {}
    for geometry, code in shapes_and_codes:
        code = str(code).strip()
        if len(code) != 4 or not code.isdigit() or code in NOT_PLACES or geometry is None or geometry.is_empty:
            continue
        point = geometry.representative_point()
        west, south, east, north = geometry.bounds
        out[code] = [round(point.y, 3), round(point.x, 3), round(south, 3), round(west, 3), round(north, 3),
                     round(east, 3)]
    return dict(sorted(out.items()))


def read_zip(data: bytes):
    """Yield (shapely geometry, POA code) from an ABS POA shapefile zip."""
    import shapefile  # pyshp
    from shapely.geometry import shape

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        stem = next(n[:-4] for n in archive.namelist() if n.lower().endswith(".shp"))
        reader = shapefile.Reader(shp=io.BytesIO(archive.read(f"{stem}.shp")),
                                  dbf=io.BytesIO(archive.read(f"{stem}.dbf")),
                                  shx=io.BytesIO(archive.read(f"{stem}.shx")))
        fields = [f[0] for f in reader.fields[1:]]
        key = next(f for f in fields if f.upper().startswith("POA_CODE"))
        for record in reader.iterShapeRecords():
            # Non-spatial rows (9494 No usual address, 9797 Migratory) have a NULL shape: no GeoJSON
            if record.shape.shapeType == shapefile.NULL or not record.shape.points:
                yield None, record.record[key]
                continue
            yield shape(record.shape.__geo_interface__), record.record[key]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--zip", type=Path, help="a downloaded POA shapefile zip")
    source.add_argument("--url", default=DEFAULT_URL, help="where to download it (https)")
    parser.add_argument("--edition", default="ASGS Edition 3 (2021)", help="for the source note")
    args = parser.parse_args()
    if args.zip:
        data = args.zip.read_bytes()
    else:
        if not args.url.startswith("https://"):
            raise SystemExit("refusing non-https URL")
        request = urllib.request.Request(args.url, headers={"User-Agent": "energy-tariff-assistant"})  # noqa: S310
        with urllib.request.urlopen(request, timeout=300) as response:  # noqa: S310 - https only
            data = response.read()
    table = points(read_zip(data))
    if len(table) < 2000:
        print(f"Only {len(table)} postcodes read: not writing", file=sys.stderr)
        return 2
    body = {"format": "eta_postcode_points", "version": 1,
            "source": f"ABS Postal Areas, {args.edition}", "licence": LICENCE, "postcodes": table}
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(body, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(REPO_ROOT)}: {len(table)} postcodes, {OUTPUT.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
