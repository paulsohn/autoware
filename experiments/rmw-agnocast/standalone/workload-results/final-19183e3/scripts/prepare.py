from pathlib import Path
g=Path('build/early/generic')
f=g/'full-990eb5c'
u=g/'final-19183e3'
for name in ('host.sh paths.sh road-runtime.sh view-runtime.sh pressure-runtime.sh batch.sh crop.sh sync.sh pressure-sync.sh view.sh road-env.sh run_case.py run_detail.py road.sh queue.sh series.sh summarize.py table.py').split():
 s=(f/name).read_text().replace(f.name,u.name).replace(u.name+'/pressure/build/',f.name+'/pressure/build/')
 s=s.replace('select-wait/testinstall/rmw_agnocast/lib/librmw_agnocast.so',u.name+'/fixed.so')
 if name=='paths.sh':
  s=s.replace('hook="$AGNOCAST_HOOK"', '''export PATH_BENCH_EXPECT_RMW=/ws/build/early/generic/review-990eb5c/install/rmw_agnocast/lib/librmw_agnocast.so
    export LD_LIBRARY_PATH="${PATH_BENCH_EXPECT_RMW%/*}:$LD_LIBRARY_PATH"
    cmp "$PATH_BENCH_EXPECT_RMW" /ws/build/early/generic/final-19183e3/fixed.so
    hook="$AGNOCAST_HOOK"''')
 if name=='batch.sh':
  s=s.replace('bash "$f/$job.sh"', '''task=$job
   if [[ $stack == cpp && $kind == saturation ]];then task=pressure-sync;fi
   bash "$f/$task.sh"''').replace('< 4096','< 6500')
 if name=='road-env.sh':
  s+='\ncmp "$ROAD_PREFIX/rmw_agnocast/lib/librmw_agnocast.so" build/early/generic/final-19183e3/fixed.so\n'
 if name=='queue.sh':
  s=s.replace('source build/early/generic/final-19183e3/host.sh','g=build/early/generic; f=$g/final-19183e3').replace('< 4096','< 6500')
 if name=='series.sh':s=s.replace('cpp-coarse-1r','cpp-coarse-1')
 if name=='summarize.py':
  s='import os\n'+s.replace("'55852476 '","str(os.stat('fixed.so').st_ino)+' '")
  s='\n'.join(l for l in s.splitlines() if 'and trial' not in l)+'\n'
 (u/name).write_text(s)
