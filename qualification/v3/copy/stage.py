"""Generate a local replay from the profile harness without changing that campaign."""
from pathlib import Path

q = Path(__file__).resolve().parent
src = q.parent/'profile'
dst = q.parents[2]/'build'/'copy-run'
dst.mkdir()
s = (src/'measure.py').read_text().split('if arm in ("native","base"')[0]
s = s.replace('    if extra == "Empty":','''    if extra == "Short":
        child_env["SHORT_LABELS"] = "1"
    if extra == "Empty":''')
s = s.replace('        with open(f"/logs/{name}.csv"', '''        traced = arm.startswith("copy-")
        if traced:
            markers = [line.split() for line in (Path(tmp)/'markers').read_text().splitlines()]
            assert len(markers) == frames
        with open(f"/logs/{name}.csv"''')
s = s.replace('"same"])','''"same"] +
                (["before","reserve","assign","after","faults","switches","cpu","first","last","src","dst"] if traced else []))''')
s = s.replace('                writer.writerow([pub-start','''                trace = []
                if traced:
                    m = markers[i]
                    a,b,c,d = map(int,m[:4])
                    low, high = (pub,sent) if kind == "path" else (admitted,end)
                    if not low <= a <= b <= c <= d <= high:
                        raise ValueError((name,i,low,m,high))
                    trace = [b-low,c-b,d-c,high-d] + m[4:]
                writer.writerow([pub-start''').replace('end-start,same])','end-start,same]+trace)')
s += '''
if arm == "copy-trial":
    for label in ("", "Short", "Empty"):
        run("path",512,10,label)
run("image",4194304,10)
'''
(dst/'measure.py').write_text(s)
s = (src/'run').read_text()
s = s.replace('here=$(dirname "$(realpath "$0")")','here=$(dirname "$(realpath "$0")")').replace('$here/../../../build','$here/..')
s = s.replace('focus-$mode','materialize-$mode').replace('profile-probe','copy-probe')
s = s.replace('profile-*/ws/install/rmw','copy-*/ws/install/rmw').replace('    *) lib=profile-$arm/ws/install;;','''    packed) lib=profile-packed/ws/install;;
    *) lib=$arm/ws/install;;''')
s = s.replace('copy-*/ws/install/rmw','{profile-packed,copy-*}/ws/install/rmw')
s = s.replace('smoke) block 0 base packed native direct early cached-layout;;','smoke) block 0 base packed copy-trial copy-profile-packed;;')
s = s[:s.index('  block 1 native')] + '''  block 1 base packed copy-trial copy-profile-packed
  block 2 copy-profile-packed copy-trial packed base
  block 3 packed copy-profile-packed base copy-trial
  block 4 copy-trial base copy-profile-packed packed
  block 5 base packed
  block 6 packed base;;
''' + s[s.index(' *) exit 2;;'):]
s = s.replace('sleep 5;done >"$out/memory" &','sleep 5;done 9>&- >"$out/memory" &')
(dst/'run').write_text(s)
