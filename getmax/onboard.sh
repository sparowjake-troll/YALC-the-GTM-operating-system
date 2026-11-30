#!/bin/sh
# 30 Nov: YALC onboarding for GetMax on free models (run inside docker yalc)
cd /root
yalc-gtm start --discard-preview >/dev/null 2>&1
timeout 1200 yalc-gtm start --non-interactive --company-name GetMax \
  --website https://sriram.getmaxsolutions.com/ --docs /root/getmax_context.md \
  --icp-summary "US medical practices, RCM and billing companies, and any B2B company that needs more qualified leads" \
  > /root/onboard4.log 2>&1
grep -vE '^\s*$' /root/onboard4.log | sed -n '/Step 2/,$p' | tail -30
