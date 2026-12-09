#!/usr/bin/env bash
# probe5 - solver definitivo: JS inline do desafio em node c/ shim completo -> cookie -> retry.
set -u
BASE="https://rotaverdegoias.com.br"
FORMS="$BASE/wp-content/uploads/elementor/forms/"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
OUT=/tmp/rvgp5; mkdir -p "$OUT"
log(){ echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$OUT/probe5.log"; }
log "=== PROBE5 START ==="
curl -s --max-time 25 -A "$UA" "$BASE/" -o "$OUT/ch.html"
log "challenge page: $(wc -c < "$OUT/ch.html") bytes"
python3 - "$OUT/ch.html" "$OUT/inline.js" <<'PYEOF'
import re, sys
html = open(sys.argv[1], encoding="utf-8", errors="replace").read()
blocks = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", html, re.S)
open(sys.argv[2], "w", encoding="utf-8").write("\n;\n".join(blocks))
print("inline blocks:", len(blocks), "bytes:", sum(len(b) for b in blocks))
PYEOF
log "inline.js: $(wc -c < "$OUT/inline.js") bytes"
head -c 500 "$OUT/inline.js" | tr '\n' ' '
echo
curl -s --max-time 25 -A "$UA" -H "Referer: $BASE/" -H "Sec-Fetch-Dest: script" -o "$OUT/jsc2.js" -w 'jsc2-com-referer=%{http_code} %{size_download}B\n' "$BASE/hcdn-cgi/jschallenge"
cat > "$OUT/solve2.js" <<'NEOF'
const fs = require("fs");
const js = fs.readFileSync(process.argv[2], "utf8");
const store = {};
function mkEl() { return { style: {}, setAttribute(){}, appendChild(){}, contentWindow: null, srcdoc: "", src: "" }; }
global.document = {
  get cookie() { return Object.entries(store).map(([k,v]) => k+"="+v).join("; "); },
  set cookie(v) { const [kv] = String(v).split(";"); const i = kv.indexOf("="); if (i > 0) store[kv.slice(0,i).trim()] = kv.slice(i+1).trim(); },
  createElement: mkEl, getElementById: () => mkEl(), querySelector: () => mkEl(), querySelectorAll: () => [],
  body: mkEl(), head: mkEl(), documentElement: mkEl(),
  write(){}, writeln(){}, addEventListener(){}, removeEventListener(){},
  location: { href: "", reload(){ global.__reloaded = (global.__reloaded||0)+1; }, pathname: "/" },
};
global.window = global;
global.self = global;
global.location = global.document.location;
global.navigator = { userAgent: "Mozilla/5.0 (X11; Linux x86_64) node-solver", sendBeacon(){ return true; } };
global.history = { pushState(){}, replaceState(){} };
const timers = [];
global.setTimeout = (fn, ms) => { timers.push(fn); return timers.length; };
global.setInterval = () => 0;
global.clearTimeout = () => {}; global.clearInterval = () => {};
global.addEventListener = () => {}; global.removeEventListener = () => {};
global.requestAnimationFrame = (fn) => { timers.push(fn); return 1; };
class FakeXHR {
  constructor(){ this.status = 200; this.readyState = 4; this.response = ""; this.responseText = ""; }
  open(){} setRequestHeader(){}
  send(){ this.getAllResponseHeaders = () => "x-hcdn-request-id: fake\n"; }
  getResponseHeader(n){ return n.toLowerCase()==="x-hcdn-request-id" ? "fake-id" : null; }
}
global.XMLHttpRequest = FakeXHR;
global.fetch = () => Promise.resolve({ status: 200, text: () => Promise.resolve(""), json: () => Promise.resolve({}), headers: { get: () => null } });
try { (new Function(js))(); } catch (e) { console.log("EXEC-ERR: " + e.message); }
for (let round = 0; round < 6 && timers.length; round++) {
  const batch = timers.splice(0, timers.length);
  batch.forEach(fn => { try { fn(); } catch (e) { console.log("TIMER-ERR: " + e.message); } });
}
console.log("COOKIES: " + JSON.stringify(store));
console.log("RELOADS: " + (global.__reloaded || 0));
NEOF
node "$OUT/solve2.js" "$OUT/inline.js" 2>&1 | head -16 | tee -a "$OUT/probe5.log"
NC=$(node "$OUT/solve2.js" "$OUT/inline.js" 2>/dev/null | grep '^COOKIES:' | sed 's/^COOKIES: //')
log "cookies do node: $NC"
if [[ -n "$NC" && "$NC" != "{}" ]]; then
  CH=$(echo "$NC" | sed 's/","/, /g; s/[{}"]//g')
  curl -s -o /dev/null -w 'page-node-cookie=%{http_code}\n' --max-time 25 -A "$UA" -H "Cookie: $CH" "$BASE/"
  curl -s -o /dev/null -w 'forms-index-node-cookie=%{http_code}\n' --head --max-time 25 -A "$UA" -H "Cookie: $CH" "${FORMS}index.php/"
  curl -s -o /dev/null -w 'forms-dead-node-cookie=%{http_code}\n' --head --max-time 25 -A "$UA" -H "Cookie: $CH" "${FORMS}deadbeef0.php/"
else
  log "jsc2 head:"
  head -c 300 "$OUT/jsc2.js" | tr '\n' ' '
  echo
fi
log "=== PROBE5 END ==="