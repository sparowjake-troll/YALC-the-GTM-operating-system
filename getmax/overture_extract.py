"""30 Nov: pull global healthcare + chosen B2B sectors from Overture Maps (free, open data) into slim parquet files.
Resumable: each Overture part file is pulled on its own into extract/parts/, skipped if already done, retried on network drops.
Then split into one file per group in ./extract/.
Usage: python overture_extract.py"""
import ast
import re
import time
from pathlib import Path
import duckdb

REL = "2026-10-21.0"
BASE = f"s3://overturemaps-us-west-2/release/{REL}/theme=places/type=place/"
HERE = Path(__file__).parent
OUT = HERE / "extract"
PARTS = OUT / "parts"
PARTS.mkdir(parents=True, exist_ok=True)

HEALTH = ("dental_clinic diagnostics_imaging_or_lab_service behavioral_or_mental_health_clinic pharmacy_and_drug_store "
          "health_care specialized_health_care hospital outpatient_care_facility medical_service vision_or_eye_care_clinic "
          "primary_care_or_general_clinic pediatric_clinic specialized_medical_facility emergency_or_urgent_care_facility "
          "urgent_care_clinic walk_in_clinic specialty_hospital general_hospital").split()

# sector groups (taxonomy.primary labels) - same lists as the lead-data page
src = (HERE / "build_lead_data_page.py").read_text(encoding="utf-8")
SECTORS = ast.literal_eval("[" + src.split("SECTORS = [")[1].split(chr(10) + "]" + chr(10))[0] + "]")
LABELS = sorted({l for _, ls in SECTORS for l in ls.split()})


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:40]


def q(xs):
    return ",".join("'" + x + "'" for x in xs)


con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET threads=8; SET preserve_insertion_order=false;"
            "SET http_retries=8; SET http_retry_wait_ms=3000; SET http_timeout=120000;")
SEL = """id, names.primary AS name, brand.names.primary AS brand, basic_category, taxonomy.primary AS label,
  addresses[1].country AS country, addresses[1].region AS region, addresses[1].locality AS city,
  addresses[1].postcode AS postcode, addresses[1].freeform AS street,
  round(bbox.ymin, 6) AS lat, round(bbox.xmin, 6) AS lon,
  phones[1] AS phone, websites[1] AS website, emails[1] AS email, socials[1] AS social,
  operating_status, round(confidence, 3) AS confidence"""
WHERE = f"basic_category IN ({q(HEALTH)}) OR taxonomy.primary IN ({q(LABELS)})"

files = [r[0] for r in con.execute(f"SELECT file FROM glob('{BASE}*')").fetchall()]
print("parts", len(files), flush=True)
t0 = time.time()
for i, f in enumerate(files):
    out = PARTS / (Path(f).name.split("-c000")[0] + ".parquet")
    if out.exists():
        continue
    for attempt in range(6):
        try:
            tmp = out.with_suffix(".tmp")
            con.execute(f"COPY (SELECT {SEL} FROM read_parquet('{f}') WHERE {WHERE}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
            tmp.rename(out)
            break
        except Exception as e:
            print(f"part {i} try {attempt} failed: {str(e)[:120]}", flush=True)
            time.sleep(20 * (attempt + 1))
    else:
        raise SystemExit(f"part {i} failed 6 times, rerun to resume")
    print(f"part {i + 1}/{len(files)} done, {round(time.time() - t0)}s", flush=True)

ALL = (PARTS / "*.parquet").as_posix()
con.execute(f"CREATE VIEW pick AS SELECT * FROM read_parquet('{ALL}')")
print("pulled", con.execute("SELECT count(*) FROM pick").fetchone()[0], "rows", flush=True)


def dump(name, where):
    f = OUT / f"{name}.parquet"
    con.execute(f"COPY (SELECT * FROM pick WHERE {where} ORDER BY country, region, city) TO '{f.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    n = con.execute(f"SELECT count(*) FROM '{f.as_posix()}'").fetchone()[0]
    print(f"{name}\t{n}\t{f.stat().st_size / 1e6:.1f} MB", flush=True)


dump("healthcare_global", f"basic_category IN ({q(HEALTH)})")
for name, ls in SECTORS:
    dump("b2b_" + slug(name), f"label IN ({q(ls.split())}) AND basic_category NOT IN ({q(HEALTH)})")
print("done in", round(time.time() - t0), "s", flush=True)
