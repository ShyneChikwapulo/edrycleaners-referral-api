#!/usr/bin/env bash
# End-to-end walkthrough against a running server.
#   terminal 1:  APP_ENV=development python -m uvicorn app.main:app --port 8000
#   terminal 2:  ./demo.sh
# Works on macOS (bash 3.2, BSD tools) and Linux. Set WEBHOOK_SECRET on both sides to demo signing.
set -euo pipefail

BASE=${BASE:-http://localhost:8000}
APP_KEY=${APP_API_KEY:-dev-app-key}
ADMIN_KEY=${ADMIN_API_KEY:-dev-admin-key}
JSON='Content-Type: application/json'

if ! curl -fs "$BASE/health" >/dev/null; then
  echo "Can't reach $BASE. Start it first:  APP_ENV=development python -m uvicorn app.main:app --port 8000" >&2
  exit 1
fi

days_ago() {  # prints an ISO timestamp N days in the past (portable: no GNU date)
  python3 -c "from datetime import datetime, timedelta, timezone; print((datetime.now(timezone.utc) - timedelta(days=$1)).strftime('%Y-%m-%dT%H:%M:%SZ'))"
}

json_field() {  # json_field <field>   (reads JSON on stdin)
  python3 -c "import sys, json; print(json.load(sys.stdin)['$1'])"
}

post_app() {  # post_app <path> <json-body>; signs the body when WEBHOOK_SECRET is set
  local sig=() ts
  if [ -n "${WEBHOOK_SECRET:-}" ]; then
    ts=$(date +%s)
    sig=(-H "X-Timestamp: $ts" -H "X-Signature: sha256=$(printf '%s\nPOST\n%s\n%s' "$ts" "$1" "$2" \
      | openssl dgst -sha256 -hmac "$WEBHOOK_SECRET" | awk '{print $NF}')")
  fi
  curl -s -X POST "$BASE$1" -H "X-API-Key: $APP_KEY" -H "$JSON" ${sig[@]+"${sig[@]}"} -d "$2"
}

NOW=$(days_ago 0)
APPROVED=$(days_ago 10)
MONTH=$(python3 -c "from datetime import datetime, timezone; print(datetime.now(timezone.utc).strftime('%Y-%m'))")
PARTNER="prov-$(date +%s)"   # unique per run so the demo can be repeated

echo "1) Founder creates an ambassador (10% of E Dry's revenue, 12 months, R100 bounty)"
AMB=$(curl -s -X POST "$BASE/v1/ambassadors" -H "X-Admin-Key: $ADMIN_KEY" -H "$JSON" \
  -d '{"name":"Shine","contact":"shine@example.com","commission_bps":1000,"window_months":12,"bounty_cents":10000}')
echo "$AMB"
CODE=$(echo "$AMB" | json_field code)
TOKEN=$(echo "$AMB" | json_field dashboard_token)

echo; echo "2) App validates the code on the signup screen"
curl -s "$BASE/v1/codes/$CODE" -H "X-API-Key: $APP_KEY"

echo; echo; echo "3) A dry cleaner signs up with the code"
post_app /v1/referrals "{\"code\":\"$CODE\",\"referee_type\":\"provider\",\"referee_ref\":\"$PARTNER\",\"referee_name\":\"Randburg Express Cleaners\"}"

echo; echo; echo "4) The verification team approves them (pays the R100 bounty)"
post_app /v1/events/approved "{\"referee_type\":\"provider\",\"referee_ref\":\"$PARTNER\",\"approved_at\":\"$APPROVED\"}"

ORDER="EDC-$(date +%s)"
ORDER_BODY="{\"referee_type\":\"provider\",\"referee_ref\":\"$PARTNER\",\"order_ref\":\"$ORDER\",\"platform_revenue_cents\":4500,\"completed_at\":\"$NOW\"}"
echo; echo; echo "5) An order completes. E Dry's 25% cut of a R180 suit is R45, so the ambassador earns 10% = R4.50"
post_app /v1/events/order-completed "$ORDER_BODY"
echo; echo "   Retrying the same event is safe (no double pay):"
post_app /v1/events/order-completed "$ORDER_BODY"

echo; echo; echo "6) The ambassador checks their own statement"
curl -s "$BASE/v1/me/statement" -H "X-Ambassador-Token: $TOKEN"

echo; echo; echo "7) The founder pulls the payout report for $MONTH (pay by the 7th)"
curl -s "$BASE/v1/payouts?month=$MONTH" -H "X-Admin-Key: $ADMIN_KEY"
echo
