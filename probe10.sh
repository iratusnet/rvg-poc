#!/usr/bin/env bash
# probe10 - gravar o XHR do desafio: concatena ext.js + inline blocks, roda em node c/ shim gravador,
# imprime method/url/headers/body exatos, e faz o replay em curl.
set -u
BASE="https://rotaverdegoias.com.br"
FORMS="$BASE/wp-content/uploads/elementor/forms/"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
OUT=/tmp/rvgp10; mkdir -p "$OUT"
log(){ echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$OUT/probe10.log"; }
log "=== PROBE10 START ==="
curl -s --max-time 25 -A "$UA" "$BASE/" -o "$OUT/ch.html"
curl -s --max-time 25 -A "$UA" -H "Referer: $BASE/" "$BASE/hcdn-cgi/jschallenge" -o "$OUT/ext.js"
log "ch.html=$(wc -c < "$OUT/ch.html")B ext.js=$(wc -c < "$OUT/ext.js")B"
python3 - "$OUT/ch.html" "$OUT/ext.js" "$OUT/full.js" <<'PYEOF'
import re, sys
html = open(sys.argv[1], encoding="utf-8", errors="replace").read()
ext = open(sys.argv[2], encoding="utf-8", errors="replace").read()
blocks = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", html, re.S)
full = ext + "\n;\n" + "\n;\n".join(blocks)
open(sys.argv[3], "w", encoding="utf-8").write(full)
print("inline blocks:", len(blocks), "full.js bytes:", len(full))
PYEOF
cat > "$OUT/rec.js" <<'NEOF'
const fs = require("fs");
const js = fs.readFileSync(process.argv[2], "utf8");
const store = {};
function mkEl() { return { style: {}, setAttribute(){}, appendChild(){}, contentWindow: null, srcdoc: "", src: "", textContent: "" }; }
global.document = {
  get cookie() { return Object.entries(store).map(([k,v]) => k+"="+v).join("; "); },
  set cookie(v) { const [kv] = String(v).split(";"); const i = kv.indexOf("="); if (i > 0) store[kv.slice(0,i).trim()] = kv.slice(i+1).trim(); },
  createElement: mkEl, getElementById: () => mkEl(), querySelector: () => mkEl(), querySelectorAll: () => [],
  body: mkEl(), head: mkEl(), documentElement: mkEl(),
  write(){}, writeln(){}, addEventListener(){}, removeEventListener(){},
};
global.window = global; global.self = global;
global.location = { href: "", reload(){ global.__reloaded = (global.__reloaded||0)+1; }, pathname: "/" };
global.navigator = { userAgent: "node-solver", sendBeacon(){ return true; } };
global.history = { pushState(){}, replaceState(){} };
const timers = [];
global.setTimeout = (fn, ms) => { timers.push(fn); return timers.length; };
global.setInterval = () => 0;
global.clearTimeout = () => {}; global.clearInterval = () => {};
global.addEventListener = () => {}; global.removeEventListener = () => {};
global.requestAnimationFrame = (fn) => { timers.push(fn); return 1; };
const recs = [];
class RecXHR {
  constructor(){ this.status = 200; this.readyState = 4; this.response = ""; this.responseText = ""; this._m = null; this._u = null; this._h = {}; this._b = null; }
  open(m, u){ this._m = m; this._u = u; }
  setRequestHeader(k, v){ this._h[k] = v; }
  send(b){
    this._b = b;
    recs.push({ m: this._m, u: this._u, h: this._h, b: b === undefined ? null : String(b) });
    if (this.onload) { try { this.onload(); } catch(e){} }
    if (this.onreadystatechange) { try { this.onreadystatechange(); } catch(e){} }
  }
  getResponseHeader(n){ return n.toLowerCase() === "x-hcdn-request-id" ? "fake-id" : null; }
  getAllResponseHeaders(){ return "x-hcdn-request-id: fake-id\n"; }
}
global.XMLHttpRequest = RecXHR;
global.fetch = () => Promise.resolve({ status: 200, text: () => Promise.resolve(""), json: () => Promise.resolve({}), headers: { get: () => null } });
try { (new Function(js))(); } catch (e) { console.log("EXEC-ERR: " + e.message); }
(async () => {
  for (let round = 0; round < 8 && timers.length; round++) {
    const batch = timers.splice(0, timers.length);
    for (const fn of batch) { try { fn(); } catch (e) { console.log("TIMER-ERR: " + e.message); } }
    await new Promise(r => setImmediate(r));
  }
  console.log("RECS: " + JSON.stringify(recs, null, 1));
  console.log("COOKIES: " + JSON.stringify(store));
  console.log("RELOADS: " + (global.__reloaded || 0));
})();
NEOF
node "$OUT/rec.js" "$OUT/full.js" 2>&1 | tee -a "$OUT/probe10.log" | head -60
log "--- replay do XHR gravado em curl ---"
M=$(grep -oE '"m": *"[^"]*"' "$OUT/probe10.log" | head -1 | sed 's/.*"\([^"]*\)"$/\1/')
U=$(grep -oE '"u": *"[^"]*"' "$OUT/probe10.log" | head -1 | sed 's/.*"\([^"]*\)"$/\1/')
B=$(grep -oE '"b": *"[^"]*"' "$OUT/probe10.log" | head -1 | sed 's/.*"\([^"]*\)"$/\1/')
H=$(grep -oE '"[a-z-]+": *"[^"]*"' "$OUT/probe10.log" | grep -v '"m"\|"u"\|"b"' | head -3 | tr '\n' ' ')
log "XHR: m=[$M] u=[$U] b=[$B] h=[$H]"
if [[ -n "$M" && -n "$U" ]]; then
  # replay: curl com o metodo/url/body gravados + jar
  ARGS=(-s -D "$OUT/rh.txt" -c "$OUT/rj.txt" -o "$OUT/rb.txt" -w 'replay=%{http_code} %{size_download}B\n' --max-time 25 -A "$UA" -H "Referer: $BASE/")
  [[ "$M" != "GET" ]] && ARGS+=(-X "$M")
  [[ -n "$B" ]] && ARGS+=(--data-raw "$B")
  curl "${ARGS[@]}" "$BASE$U"
  tr -d '\r' < "$OUT/rh.txt" | grep -iE 'HTTP/|set-cookie|location' | head -6 | tee -a "$OUT/probe10.log"
  curl -s -b "$OUT/rj.txt" -o /dev/null -w 'page-pos-replay=%{http_code}\n' --max-time 25 -A "$UA" "$BASE/"
  curl -s -b "$OUT/rj.txt" -o /dev/null -w 'forms-index-pos-replay=%{http_code}\n' --head --max-time 25 -A "$UA" "${FORMS}index.php/"
  curl -s -b "$OUT/rj.txt" -o /dev/null -w 'forms-dead-pos-replay=%{http_code}\n' --head --max-time 25 -A "$UA" "${FORMS}deadbeef0.php/"
fi
log "=== PROBE10 END ==="