"""30 Nov: create private free-tier bucket getmax-places (Standard tier, no public access) and upload extract/*.parquet.
Usage: python oci_bucket.py [upload]"""
import sys
from pathlib import Path
import oci
from oci.object_storage.models import CreateBucketDetails
c = oci.config.from_file(); t = c["tenancy"]
os_ = oci.object_storage.ObjectStorageClient(c); ns = os_.get_namespace().data
B = "getmax-places"
if B not in [b.name for b in os_.list_buckets(ns, t).data]:
    os_.create_bucket(ns, CreateBucketDetails(name=B, compartment_id=t, public_access_type="NoPublicAccess", storage_tier="Standard"))
    print("created", B)
if len(sys.argv) > 1 and sys.argv[1] == "upload":
    up = oci.object_storage.UploadManager(os_, allow_parallel_uploads=True)
    for f in sorted((Path(__file__).parent / "extract").glob("*.parquet")):
        up.upload_file(ns, B, f"overture/2026-10-21/{f.name}", str(f))
        print("uploaded", f.name, round(f.stat().st_size / 1e6, 1), "MB")
tot = sum(o.size or 0 for o in os_.list_objects(ns, B, fields="size").data.objects)
print("bucket", B, "objects total", round(tot / 1e6, 1), "MB of 20,000 MB free")
