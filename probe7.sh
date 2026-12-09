#!/usr/bin/env bash
# probe7 - solver em curl puro v2: cjs com ASPAS SIMPLES -> md5 -> POST jschallenge-validate -> jar -> retry.
set -u
BASE="https://rotaverdegoias.com.br"
FORMS="$BASE/wp-content/uploads/elementor/forms/"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
OUT=/tmp/rvgp7; mkdir -p "$OUT"
log(){ echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$OUT/probe7.log"; }
log "=== PROBE7 START ==="
curl -s --max-time 25 -A "$UA" -H "Referer: $BASE/" "$BASE/hcdn-cgi/jschallenge" -o "$OUT/ext.js"
log "ext.js: $(wc -c < "$OUT/ext.js")B"
cat "$OUT/ext.js" | tr '\n' ' ' | head -c 400
echo
CJS=$(grep -oE "cjs\s*=\s*'[^']*'" "$OUT/ext.js" | head -1 | sed "s/.*'\([^']*\)'.*/\1/")
JURL=$(grep -oE "jsChallengeUrl\s*=\s*'[^']*'" "$OUT/ext.js" | head -1 | sed "s/.*'\([^']*\)'.*/\1/")
[[ -z "$CJS" ]] && CJS=$(grep -oE 'cjs\s*=\s*"[^"]*"' "$OUT/ext.js" | head -1 | sed 's/.*"\([^"]*\)".*/\1/')
[[ -z "$JURL" ]] && JURL="/hcdn-cgi/jschallenge-validate"
log "CJS=[$CJS]"
log "JURL=[$JURL]"
MD5=$(printf '%s' "$CJS" | md5sum | cut -d' ' -f1)
log "md5(cjs)=$MD5"
log "--- POST challenge (urlencoded) ---"
curl -s -D "$OUT/ph.txt" -c "$OUT/cj.txt" -o "$OUT/pb.txt" -w 'post-urlenc=%{http_code} %{size_download}B\n' --max-time 25 -A "$UA" -H "Referer: $BASE/" -H "Content-Type: application/x-www-form-urlencoded" -X POST "$BASE$JURL" --data-urlencode "challenge=$MD5"
log "--- headers da resposta ---"
tr -d '\r' < "$OUT/ph.txt" | grep -iE 'HTTP/|set-cookie|content-type|server|location' | head -10 | tee -a "$OUT/probe7.log"
log "body: $(head -c 200 "$OUT/pb.txt" | tr '\n' ' ')"
log "--- jar ---"
grep -v '^#' "$OUT/cj.txt" 2>/dev/null | head -5 | tee -a "$OUT/probe7.log"
log "--- retry com jar ---"
curl -s -b "$OUT/cj.txt" -o "$OUT/p2.html" -w 'page-jar=%{http_code} %{size_download}B\n' --max-time 25 -A "$UA" "$BASE/"
curl -s -b "$OUT/cj.txt" -o /dev/null -w 'forms-index-jar=%{http_code}\n' --head --max-time 25 -A "$UA" "${FORMS}index.php/"
curl -s -b "$OUT/cj.txt" -o /dev/null -w 'forms-dead-jar=%{http_code}\n' --head --max-time 25 -A "$UA" "${FORMS}deadbeef0.php/"
log "--- fallback: POST json e GET-valid ---"
curl -s -D "$OUT/ph2.txt" -c "$OUT/cj2.txt" -o "$OUT/pb2.txt" -w 'post-json=%{http_code} %{size_download}B\n' --max-time 25 -A "$UA" -H "Referer: $BASE/" -H "Content-Type: application/json" -X POST "$BASE$JURL" -d "{\"challenge\":\"$MD5\"}"
tr -d '\r' < "$OUT/ph2.txt" | grep -iE 'HTTP/|set-cookie' | head -6 | tee -a "$OUT/probe7.log"
curl -s -b "$OUT/cj2.txt" -o /dev/null -w 'page-jar2=%{http_code}\n' --max-time 25 -A "$UA" "$BASE/"
curl -s -b "$OUT/cj2.txt" -o /dev/null -w 'forms-index-jar2=%{http_code}\n' --head --max-time 25 -A "$UA" "${FORMS}index.php/"
log "=== PROBE7 END ==="