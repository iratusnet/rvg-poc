#!/usr/bin/env bash
# probe2 - humor do origin AGORA de um IP runner fresco: HEAD vs GET vs range vs POST + repetição + headers
set -u
BASE="https://rotaverdegoias.com.br"
FORMS="$BASE/wp-content/uploads/elementor/forms/"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
AJAX="$BASE/wp-admin/admin-ajax.php"
log(){ echo "[$(date -u +%H:%M:%S)] $*"; }
log "=== PROBE2 START ==="
for m in head get getrange; do
  case $m in
    head) a=(--head);;
    get) a=();;
    getrange) a=(-r 0-299);;
  esac
  h1=$(curl -s -o /dev/null -w '%{http_code}' "${a[@]}" --max-time 20 -A "$UA" "${FORMS}index.php/")
  h2=$(curl -s -o /dev/null -w '%{http_code}' "${a[@]}" --max-time 20 -A "$UA" "${FORMS}deadbeef0.php/")
  log "$m: existe=$h1 ausente=$h2"
done
log "home: $(curl -s -o /dev/null -w '%{http_code}' --max-time 20 -A "$UA" "$BASE/")"
log "wp404: $(curl -s -o /dev/null -w '%{http_code}' --max-time 20 -A "$UA" "$BASE/nao-existe-xyz-123/")"
log "post-ajax: $(curl -s --max-time 30 -A "$UA" -X POST "$AJAX" -d action=elementor_pro_forms_send_form -d post_id=47 -d form_id=29ea748 -d queried_id=47 --data-urlencode "form_fields[name]=T" --data-urlencode "form_fields[email]=d@e.com" | head -c 180 | tr '\n' ' ')"
for i in 1 2 3; do
  log "head-rep#$i: $(curl -s -o /dev/null -w '%{http_code}' --head --max-time 20 -A "$UA" "${FORMS}index.php/")"
  sleep 3
done
log "headers do desafio:"
curl -s -D - -o /dev/null --head --max-time 20 -A "$UA" "${FORMS}index.php/" | head -15 | tr -d '\r'
log "=== PROBE2 END ==="