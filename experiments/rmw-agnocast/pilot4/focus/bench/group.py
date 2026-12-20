import ctypes,os,re,signal,subprocess,sys,time
from pathlib import Path
assert ctypes.CDLL(None).prctl(36,1,0,0,0)==0
root=Path('/logs')
orders=['AA AB BB BA','AB BA AA BB','BA BB AB AA','BB AA BA AB']
for n in range(int(sys.argv[1])):
 for mode in (['plain','trace'] if n%2==0 else ['trace','plain']):
    for pair in orders[(n+(mode=='trace')*2)%4].split():
        if (root/'STOP').exists():sys.exit('stop requested')
        log=root/f'{mode}-{n}-{pair}.log'
        print(time.strftime('%FT%T'),log,flush=True)
        with log.open('x') as f:
            status=subprocess.call(['timeout','-k','4','30','bash','/bench/pair',*pair,mode],stdout=f,stderr=subprocess.STDOUT)
        signal.alarm(8)
        while True:
            try:pid,rc=os.wait()
            except ChildProcessError:break
            if rc:status=1
        signal.alarm(0)
        txt=log.read_text()
        assert status==0 and [int(i) for i in re.findall(r'sample,(\d+),',txt)]==list(range(1,121)),txt[-500:]
        if mode=='trace':
            marks=[(int(i),int(v)) for i,v in re.findall(r'mark,(\d+),(-?\d+),',txt) if int(i)]
            assert [i for i,v in marks]==list(range(1,121)) and all(0<v<10**9 for i,v in marks),marks[:3]
