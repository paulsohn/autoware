"""Reuse the MessageInfo diagnostic and run a balanced three-arm Path comparison."""
from pathlib import Path

here = Path(__file__).resolve().parent
profile = here.parent / "profile"
run = here.parents[2] / "build/path-run"
run.mkdir()
s = (profile / "measure.py").read_text().split('if arm in ("native","base"')[0]
s = s.replace('    if extra == "Empty":', '''    if extra == "Short":
        child_env["SHORT_LABELS"] = "1"
    if extra == "Empty":''')
s += '''
for label in ("", "Short", "Empty"):
    run("path",512,10,label)
run("path",512,50)
'''
(run / 'measure.py').write_text(s)
s = (profile / "run").read_text().replace('$here/../../../build', '$here/..')
s = s.replace('focus-$mode', 'paths-$mode').replace('profile-probe', 'copy-probe')
s = s[:s.index('for arm in early')] + '''for gate in verified/check-rmw path-reuse/contracts; do
  (cd "$gate"; grep -qx passed status; sha256sum --quiet -c inputs.sha256)
done
''' + s[s.index('sha256sum "$here"'):]
s = s.replace('profile-*/ws/install/rmw_agnocast/lib/librmw_agnocast.so', '{verified,path-reuse}/ws/install/{agnocast_transport,rmw_agnocast}/lib/*.so')
s = s.replace('sleep 5;done >', 'sleep 5;done 9>&- >')
s = s.replace('base|direct|native) lib=$prefix;;','base|native) lib=verified/ws/install;;')
s = s.replace('*) lib=profile-$arm/ws/install;;','reuse) lib=path-reuse/ws/install;;')
s = s.replace('-v "$here:/probe:ro"', '-v "$base/$lib/agnocast_transport:/ws/install/agnocast_transport:ro" -v "$here:/probe:ro"')
s = s.replace('      python3 /probe/measure.py', '''      sha256sum install/agnocast_transport/lib/libagnocast.so > /logs/transport
      python3 /probe/measure.py''')
s = s.replace('  for i in {1..15}', '''  test "$(cut -d' ' -f1 "$dir/transport")" = "$(sha256sum "$lib/agnocast_transport/lib/libagnocast.so"|cut -d' ' -f1)"
  for i in {1..15}''')
s = s[:s.index(' smoke) block')] + ''' smoke) block 0 base reuse native;;
 measure)
  grep -qx passed "$SMOKE/status"
  cmp "$SMOKE/inputs" "$out/inputs"
  cmp "$SMOKE/image" "$out/image"
  block 1 base reuse native
  block 2 native reuse base
  block 3 reuse native base
  block 4 base native reuse
  block 5 native base reuse
  block 6 reuse base native;;
''' + s[s.index(' *) exit 2;;'):]
(run / 'run').write_text(s)
