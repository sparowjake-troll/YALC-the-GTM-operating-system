"""30 Nov: small-model test on Overture rows. Rules do the cheap work, a 2B model (Gemma E2B on Sarvesh Mac, free) does the judging.
Usage: python enrich_sample.py extract/healthcare_global.parquet US 40
Writes extract/enrich_test_<country>.csv and prints speed + a few rows."""
import csv, json, os, re, sys, time, urllib.request
from pathlib import Path
import duckdb

f, country, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
URL = os.environ.get("ENRICH_URL", "https://router.getmaxsolutions.com/v1/chat/completions")
MODEL = os.environ.get("ENRICH_MODEL", "groq/openai/gpt-oss-20b")
KEY = next((l.split("=", 1)[1].strip().strip('"') for l in open(Path.home() / ".env.migration", encoding="utf-8", errors="ignore")
            if l.startswith("OMNIROUTE_CONTABO_API_KEY=")), "")

HEALTH = ("dental_clinic diagnostics_imaging_or_lab_service behavioral_or_mental_health_clinic health_care specialized_health_care "
          "hospital outpatient_care_facility medical_service vision_or_eye_care_clinic primary_care_or_general_clinic pediatric_clinic "
          "specialized_medical_facility emergency_or_urgent_care_facility urgent_care_clinic walk_in_clinic specialty_hospital general_hospital").split()
# rule filter, no model: medical categories only, open, has a name, not a branded chain, has a website or phone
rows = duckdb.sql(f"""SELECT name, brand, basic_category, label, city, region, website, phone, email
  FROM (SELECT * FROM '{f}' WHERE country = '{country}' AND operating_status = 'open' AND name IS NOT NULL
        AND basic_category IN ({",".join("'" + h + "'" for h in HEALTH)}) AND brand IS NULL
        AND (website IS NOT NULL OR phone IS NOT NULL))
  USING SAMPLE {n} ROWS (reservoir, 7)""").fetchall()
cols = ["name", "brand", "basic_category", "label", "city", "region", "website", "phone", "email"]

PROMPT = """You sort US healthcare businesses for a medical billing (RCM) company. Answer JSON only:
{"type": short type of business, "specialty": medical specialty or "none",
 "owner": "independent" | "group" | "chain" | "hospital" | "unknown",
 "bills_insurance": true/false, "rcm_fit": 0-5, "why": max 12 words, must mention this business}
rcm_fit rules (be strict, most places are NOT 5):
5 = independent doctor, therapist, dental or specialty practice whose services are usually paid by insurance (primary care, internal med, cardiology, ortho, PT, mental health therapy, general dentistry).
3-4 = likely bills insurance but unclear size or owner, or a group of several locations.
1-2 = mostly cash pay (cosmetic, med spa, aesthetics, wellness, chiropractic cash, lab draw station), or part of a hospital or big chain.
0 = not a care provider (supplier, school, research, blood/plasma donation, vendor) or not healthcare.
Business: """

def ask(d):
    body = {"model": MODEL, "temperature": 0, "max_tokens": 600,
            "messages": [{"role": "user", "content": PROMPT + json.dumps(d)}], "stream": False}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + KEY, "User-Agent": "getmax-enrich/1.0"})
    t = json.load(urllib.request.urlopen(req, timeout=60))["choices"][0]["message"]["content"]
    m = re.search(r"\{.*\}", t, re.S)
    return json.loads(m.group(0)) if m else {}

out, t0, bad = [], time.time(), 0
for r in rows:
    d = dict(zip(cols, r))
    # rules, no model
    dom = re.sub(r"^https?://(www\.)?", "", d["website"] or "").split("/")[0].lower()
    d["domain"] = dom
    d["email_on_domain"] = bool(d["email"] and dom and d["email"].lower().endswith(dom))
    d["chain_by_brand"] = bool(d["brand"])
    try:
        d.update(ask({k: d[k] for k in ("name", "brand", "basic_category", "label", "city", "website")}))
    except Exception as e:
        bad += 1
        d["why"] = f"model error {type(e).__name__}"
    out.append(d)
sec = time.time() - t0
p = Path(f).parent / f"enrich_test_{country}.csv"
keys = list(dict.fromkeys(k for d in out for k in d))
with open(p, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, keys); w.writeheader(); w.writerows(out)
print(f"{len(out)} rows, {bad} errors, {sec:.0f}s, {sec / max(len(out), 1):.2f}s/row -> {p}")
for d in sorted(out, key=lambda d: -int(d.get("rcm_fit") or 0))[:8]:
    print(d.get("rcm_fit"), "|", d["name"], "|", d.get("type"), "|", d.get("owner"), "|", d.get("why"))
