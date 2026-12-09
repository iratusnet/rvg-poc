#!/usr/bin/env bash
# probe4 - o jschallenge E PASSAVEL em curl? Endpoint /hcdn-cgi/jschallenge (headers/corpo) + node shim.
set -u
BASE="https://rotaverdegoias.com.br"
FORMS="$BASE/wp-content/uploads/elementor/forms/"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
OUT=/tmp/rvgp4; mkdir -p "$OUT"
log(){ echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$OUT/probe4.log"; }
log "=== PROBE4 START ==="
curl -s -D "$OUT/jh.txt" --max-time 25 -A "$UA" "$BASE/hcdn-cgi/jschallenge" -o "$OUT/jsc.js"
log "jschallenge headers:"
tr -d '\r' < "$OUT/jh.txt" | head -12
log "jschallenge corpo: $(wc -c < "$OUT/jsc.js") bytes"
head -c 1800 "$OUT/jsc.js" | tr '\n' ' '
echo
CS=$(tr -d '\r' < "$OUT/jh.txt" | grep -i '^set-cookie:' | head -1 | sed 's/^[Ss]et-[Cc]ookie: *//' | cut -d';' -f1)
log "set-cookie extraido: [$CS]"
if [[ -n "$CS" ]]; then
  curl -s -o "$OUT/p2.html" -w 'page-com-cookie=%{http_code} %{size_download}B\n' --max-time 25 -A "$UA" -H "Cookie: $CS" "$BASE/"
  curl -s -o /dev/null -w 'forms-index-com-cookie=%{http_code}\n' --head --max-time 25 -A "$UA" -H "Cookie: $CS" "${FORMS}index.php/"
  curl -s -o /dev/null -w 'forms-dead-com-cookie=%{http_code}\n' --head --max-time 25 -A "$UA" -H "Cookie: $CS" "${FORMS}deadbeef0.php/"
fi
cat > "$OUT/solve.js" <<'NEOF'
const fs = require("fs");
const js = fs.readFileSync(process.argv[2], "utf8");
const store = {};
global.document = {
  get cookie() { return Object.entries(store).map(([k,v]) => k+"="+v).join("; "); },
  set cookie(v) { const [kv] = String(v).split(";"); const i = kv.indexOf("="); if (i > 0) store[kv.slice(0,i).trim()] = kv.slice(i+1).trim(); },
  createElement: () => ({ style: {}, setAttribute(){}, appendChild(){} }),
  body: { appendChild(){} },
  write(){}, writeln(){},
};
global.window = global;
global.location = { reload(){ global.__reloaded = (global.__reloaded||0)+1; }, href: "" };
global.navigator = { userAgent: "node-solver" };
const timers = [];
global.setTimeout = (fn, ms) => { timers.push(fn); return timers.length; };
global.setInterval = () => 0;
global.clearTimeout = () => {};
global.fetch = () => Promise.resolve({ text: () => Promise.resolve(""), json: () => Promise.resolve({}) });
try { (new Function(js))(); } catch (e) { console.log("EXEC-ERR: " + e.message); }
timers.forEach(fn => { try { fn(); } catch (e) { console.log("TIMER-ERR: " + e.message); } });
console.log("COOKIES: " + JSON.stringify(store));
console.log("RELOADS: " + (global.__reloaded || 0));
NEOF
node "$OUT/solve.js" "$OUT/jsc.js" 2>&1 | head -14 | tee -a "$OUT/probe4.log"
NC=$(node "$OUT/solve.js" "$OUT/jsc.js" 2>/dev/null | grep '^COOKIES:' | sed 's/^COOKIES: //')
log "cookies do node: $NC"
if [[ -n "$NC" && "$NC" != "{}" ]]; then
  COOKIE_HEADER=$(echo "$NC" | sed 's/","/, /g; s/[{}"]//g')
  curl -s -o /dev/null -w 'page-node-cookie=%{http_code}\n' --max-time 25 -A "$UA" -H "Cookie: $COOKIE_HEADER" "$BASE/"
  curl -s -o /dev/null -w 'forms-index-node-cookie=%{http_code}\n' --head --max-time 25 -A "$UA" -H "Cookie: $COOKIE_HEADER" "${FORMS}index.php/"
fi
log "=== PROBE4 END ==="