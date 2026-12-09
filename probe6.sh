#!/usr/bin/env bash
# probe6 - o solver em curl puro: extrai cjs/jsChallengeUrl -> md5 -> POST challenge -> cookie -> retry.
set -u
BASE="https://rotaverdegoias.com.br"
FORMS="$BASE/wp-content/uploads/elementor/forms/"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
OUT=/tmp/rvgp6; mkdir -p "$OUT"
log(){ echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$OUT/probe6.log"; }
log "=== PROBE6 START ==="
curl -s --max-time 25 -A "$UA" "$BASE/" -o "$OUT/ch.html"
curl -s --max-time 25 -A "$UA" -H "Referer: $BASE/" "$BASE/hcdn-cgi/jschallenge" -o "$OUT/ext.js"
log "ch.html=$(wc -c < "$OUT/ch.html")B ext.js=$(wc -c < "$OUT/ext.js")B"
log "--- ext.js (integral) ---"
cat "$OUT/ext.js" | tr '\n' ' '
echo
log "--- candidatos cjs/jsChallengeUrl ---"
grep -oE '(var |let |const )?(cjs|jsChallengeUrl)\s*=\s*[^,;]{1,100}' "$OUT/ch.html" "$OUT/ext.js" | head -8 | tee -a "$OUT/probe6.log"
CJS=$(grep -oE 'cjs\s*=\s*"[^"]*"' "$OUT/ch.html" "$OUT/ext.js" | head -1 | sed 's/.*"\([^"]*\)"/\1/')
JURL=$(grep -oE 'jsChallengeUrl\s*=\s*"[^"]*"' "$OUT/ch.html" "$OUT/ext.js" | head -1 | sed 's/.*"\([^"]*\)"/\1/')
[[ -z "$JURL" ]] && JURL="/hcdn-cgi/jschallenge"
log "CJS=[$CJS]"
log "JURL=[$JURL]"
if [[ -n "$CJS" ]]; then
  MD5=$(printf '%s' "$CJS" | md5sum | cut -d' ' -f1)
  log "md5(cjs)=$MD5"
  curl -s -D "$OUT/ph.txt" -c "$OUT/cj.txt" -o "$OUT/pb.txt" -w 'post-challenge=%{http_code} %{size_download}B\n' --max-time 25 -A "$UA" -X POST "$BASE$JURL" -H "Content-Type: application/x-www-form-urlencoded" -H "Referer: $BASE/" --data-urlencode "challenge=$MD5"
  tr -d '\r' < "$OUT/ph.txt" | grep -iE 'HTTP/|set-cookie' | head -6 | tee -a "$OUT/probe6.log"
  head -c 200 "$OUT/pb.txt" | tr '\n' ' ' | tee -a "$OUT/probe6.log"
  echo
  cat "$OUT/cj.txt" | grep -v '^#' | head -5 | tee -a "$OUT/probe6.log"
  curl -s -b "$OUT/cj.txt" -o /dev/null -w 'page-com-jar=%{http_code}\n' --max-time 25 -A "$UA" "$BASE/"
  curl -s -b "$OUT/cj.txt" -o /dev/null -w 'forms-index-com-jar=%{http_code}\n' --head --max-time 25 -A "$UA" "${FORMS}index.php/"
  curl -s -b "$OUT/cj.txt" -o /dev/null -w 'forms-dead-com-jar=%{http_code}\n' --head --max-time 25 -A "$UA" "${FORMS}deadbeef0.php/"
else
  log "cjs NAO encontrado - strings do ext.js:"
  grep -oE '[A-Za-z_$][A-Za-z0-9_$]*\s*=\s*"[^"]{2,80}"' "$OUT/ext.js" | head -12 | tee -a "$OUT/probe6.log"
  log "--- fim do ch.html (onde cjs deve morar) ---"
  tail -c 800 "$OUT/ch.html" | tr '\n' ' ' | tee -a "$OUT/probe6.log"
  echo
fi
log "=== PROBE6 END ==="