# GetMax changes to YALC

Branch `getmax` = upstream YALC + our add-ons. Upstream stays on `main`; pull it with `git fetch upstream && git merge upstream/main`.

| File | What it does |
|---|---|
| model_rewrite_proxy.py | Lets YALC run on free OmniRoute models instead of a paid Claude key (swaps claude-* model names). Runs on Contabo as systemd `yalc-model-proxy`. |
| onboard.sh | Non-interactive onboarding for GetMax inside the `yalc` docker container. |
| overture_extract.py | Pulls healthcare + 13 B2B sectors from Overture Maps (free open data) into parquet files. Resumable. |
| enrich_sample.py | Rule filter + small free model that scores places for RCM fit. |
| oci_bucket.py | Uploads the parquet files to our private Oracle Cloud bucket. |

No keys live in this repo. Scripts read them from the vault at run time.
