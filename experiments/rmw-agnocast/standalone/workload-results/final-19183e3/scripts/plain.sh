set -eu
u=build/early/generic/final-19183e3
test ! -f "$u/series.log"
sed -e 's|here = Path(__file__).resolve().parent|here = Path("build/early/generic/compareB").resolve()|' -e 's|edge_root = .*|edge_root = str(here)|' build/early/generic/compareB/adopt.py >"$u/plain.py"
sed -i '/exec python3 -u build\/early\/generic\/compareB\/adopt.py/i\      if [[ $1 == *-plain* ]]; then\n        export BENCH_WIRE=cpu SYNC_BYTE_INPUT=1\n        exec python3 -u build/early/generic/final-19183e3/plain.py paired "$1" 285 "$3"\n      fi' "$u/road.sh"
sed -i -E 's/ cpp-(coarse|fine)-1 / cpp-\1-1 cpp-\1-plain1 /g; s/ cpp-(coarse|fine)-2([ ;])/ cpp-\1-plain2 cpp-\1-2\2/g' "$u/series.sh"
sed -i '/r=summarize(d)/a\        if "-plain" in name: r["run"]=name.replace("cpp-","cpu-")' "$u/summarize.py"
sed -i "s/'zenoh':'Zenoh'/'zenoh':'Zenoh'/;s/ for a,title in arms.items():/ for a,title in dict(arms,cpu='RMW CPU').items():/" "$u/table.py"
bash -n "$u/series.sh"
bash -n "$u/road.sh"
sed -i 's/ cpp-fine-2 native-fine-2/ cpp-fine-plain2 cpp-fine-2 native-fine-2/' "$u/series.sh"
