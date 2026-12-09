#!/usr/bin/env bash
# probe8 - descoberta de metodo: o validate quer GET? POST? qual param? + Allow header do 405.
set -u
BASE="https://rotaverdegoias.com.br"
FORMS="$BASE/wp-content/uploads/elementor/forms/"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
OUT=/tmp/rvgp8; mkdir -p "$OUT"
log(){ echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$OUT/probe8.log"; }
log "=== PROBE8 START ==="
curl -s --max-time 25 -A "$UA" -H "Referer: $BASE/" "$BASE/hcdn-cgi/jschallenge" -o "$OUT/ext.js"
CJS=$(grep -oE "cjs\s*=\s*'[^']*'" "$OUT/ext.js" | head -1 | sed "s/.*'\([^']*\)'.*/\1/")
[[ -z "$CJS" ]] && CJS=$(grep -oE 'cjs\s*=\s*"[^"]*"' "$OUT/ext.js" | head -1 | sed 's/.*"\([^"]*\)".*/\1/')
JURL=$(grep -oE "jsChallengeUrl\s*=\s*'[^']*'" "$OUT/ext.js" | head -1 | sed "s/.*'\([^']*\)'.*/\1/")
[[ -z "$JURL" ]] && JURL="/hcdn-cgi/jschallenge-validate"
MD5=$(printf '%s' "$CJS" | md5sum | cut -d' ' -f1)
log "CJS=[$CJS] JURL=[$JURL] md5=[$MD5]"
log "--- full headers do 405 POST (procurar Allow) ---"
curl -s -D - -o /dev/null --max-time 25 -A "$UA" -H "Referer: $BASE/" -X POST "$BASE$JURL" --data-urlencode "challenge=$MD5" | tr -d '\r' | head -20 | tee -a "$OUT/probe8.log"
log "--- variantes de metodo ---"
t(){
  local name="$1"; shift
  local code size
  code=$(curl -s -o "$OUT/last.txt" -w '%{http_code} %{size_download}B' --max-time 25 -A "$UA" -H "Referer: $BASE/" "$@")
  local sc
  sc=$(curl -s -D - -o /dev/null --max-time 25 -A "$UA" -H "Referer: $BASE/" "$@" | tr -d '\r' | grep -i '^set-cookie:' | head -1)
  log "$name -> $code | set-cookie: [$sc]"
}
t "GET-validate"      "$BASE$JURL"
t "GET-validate-q"    "$BASE$JURL?challenge=$MD5"
t "GET-validate-c"    "$BASE$JURL?c=$MD5"
t "POST-validate"     -X POST "$BASE$JURL" --data-urlencode "challenge=$MD5"
t "PUT-validate"      -X PUT "$BASE$JURL" --data-urlencode "challenge=$MD5"
t "HEAD-validate"     --head "$BASE$JURL"
t "GET-jschallenge"   "$BASE/hcdn-cgi/jschallenge"
t "GET-jschallenge-q" "$BASE/hcdn-cgi/jschallenge?challenge=$MD5"
t "POST-jschallenge"  -X POST "$BASE/hcdn-cgi/jschallenge" --data-urlencode "challenge=$MD5"
log "--- qual deles deu set-cookie? (re-testa os 2 mais provaveis com jar) ---"
for v in "GET-validate-q:$BASE$JURL?challenge=$MD5" "GET-validate-c:$BASE$JURL?c=$MD5" "POST-jschallenge:$BASE/hcdn-cgi/jschallenge"; do
  nm="${v%%:*}"; u="${v#*:}"
  rm -f "$OUT/cj_$nm.txt"
  code=$(curl -s -c "$OUT/cj_$nm.txt" -o "$OUT/r.txt" -w '%{http_code}' --max-time 25 -A "$UA" -H "Referer: $BASE/" "$u")
  page=$(curl -s -b "$OUT/cj_$nm.txt" -o /dev/null -w '%{http_code}' --max-time 25 -A "$UA" "$BASE/")
  fi=$(curl -s -b "$OUT/cj_$nm.txt" -o /dev/null -w '%{http_code}' --head --max-time 25 -A "$UA" "${FORMS}index.php/")
  log "jar[$nm] validate=$code page=$page forms-index=$fi"
done
log "=== PROBE8 END ==="