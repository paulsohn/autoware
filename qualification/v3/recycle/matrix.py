"""Derive a separate paired eight-arm matrix from the pilot runner."""
from pathlib import Path
import shutil

source = Path(__file__).resolve().parents[1]
dest = source.parents[1] / "build/meter-matrix"
dest.mkdir()
(dest/"payload").mkdir()
for name in ("run.py","report.py","inside"):
    shutil.copy2(source/"payload"/name,dest/"payload"/name)

s = (source/"campaign").read_text()
s = s.replace('$here/../../build','$here/..').replace('$here/../../src','$here/../../src')
s = s.replace('workspace=${WORKSPACE:-verified}', 'workspace=verified\n[[ $mode == benchmark || $mode == smoke ]]')
s = s.replace('out=$base/$mode-', 'out=$base/matrix-$mode-')
s = s.replace('if [[ $mode == subset && -n ${RESUME_SUBSET:-} ]];then', 'if [[ $mode == benchmark && -n ${RESUME_SUBSET:-} ]];then').replace('"$base"/subset-*','"$base"/matrix-benchmark-*')
s = s.replace('blocks=36','''blocks=64
for gate in contracts check-reliability check-pressure check-gateway check-soak;do
  (cd "path-meter/$gate"; grep -qx passed status; sha256sum --quiet -c inputs.sha256)
done
meter_hook=$base/path-meter/agnocast_heaphook/target/release/libagnocast_heaphook.so
meter_digest=$(cd path-meter; source ./env; echo "$HOOK_SHA256")
echo "$meter_digest  $meter_hook" |sha256sum -c
sha256sum "$meter_hook" path-meter/ws/install/{agnocast_transport,rmw_agnocast}/lib/*.so >> "$out/inputs.sha256"''')
a=s.index('  local -a overlay')
b=s.index('  check_host',a)
s=s[:a]+'''  local -a overlay=()
  local hook=$HOOK digest=$HOOK_SHA256 expected=verified
  case $arm in
    base|baseview) overlay=(-v "$base/verified/ws/install/rmw_agnocast:/ws/install/rmw_agnocast:ro");;
    rmw|view)
      hook=$meter_hook
      digest=$meter_digest
      expected=path-meter
      for pkg in agnocast_transport rmw_agnocast;do
        overlay+=(-v "$base/path-meter/ws/install/$pkg:/ws/install/$pkg:ro")
      done;;
  esac
''' + s[b:]
s=s.replace('"$HOOK:/libagnocast','"$hook:/libagnocast').replace('-e HOOK_SHA256 -e','-e HOOK_SHA256="$digest" -e')
a=s.index('    local expected=paired-split')
b=s.index('    cmp <(sha256sum',a)
s=s[:a]+'''    cmp <(sha256sum "$expected/ws/install/agnocast_transport/lib/libagnocast.so" | cut -d" " -f1) "$dest/data/transport"
''' +s[b:]
(dest/'campaign').write_text(s)
p=dest/'payload/run.py'
s=p.read_text().replace('    library = prefix/', '''    transport = prefix/"agnocast_transport/lib/libagnocast.so"
    (args.output/"transport").write_text(hashlib.sha256(transport.read_bytes()).hexdigest()+"\\n")
    library = prefix/''')
p.write_text(s)
p=dest/'payload/report.py'
s=p.read_text().replace('"zenoh", "view")','"zenoh", "view", "base", "baseview")')
s=s.replace('(0, 1, 5, 2, 4, 3)', '(0, 1, 7, 2, 6, 3, 5, 4)').replace('if arm == "view"','if arm in ("view","baseview")')
s=s.replace('for ref in refs]\n','for ref in refs if (ref, metric, q) in values]\n                if len(ratios)<len(refs): ratios.append(None)\n').replace('round(x, 4) for x in ratios','round(x, 4) if x is not None else "" for x in ratios')
p.write_text(s)
