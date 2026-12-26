import os, subprocess
arms = ['private','retained','reuse','hook','shared','loan']
print('round,kind,barrier,arm,ready50,ready95,release50,release95,cpu_us,minflt,peak_kib,start_kib,end_kib')
for r in range(6):
    for arm in arms[r:] + arms[:r]:
        env = os.environ.copy()
        if arm == 'retained':
            env.update(MALLOC_MMAP_THRESHOLD_='16777216', MALLOC_TRIM_THRESHOLD_='33554432')
        if arm in ('hook','shared','loan'):
            env.update(LD_PRELOAD='/hook.so')
        for kind in ['image','path']:
            for barrier in ([False,True] if kind=='image' else [False]):
                env.pop('OBSERVE_INIT',None)
                if barrier: env['OBSERVE_INIT']='1'
                out = subprocess.check_output(['install/ownership_lab/bin/probe',arm,kind], env=env, text=True, timeout=10)
                print(f'{r},{kind},{int(barrier)},{arm}'+out.strip().splitlines()[-1], flush=True)
