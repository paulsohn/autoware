import subprocess,os,time,signal
for arm in ('single','node','group','traced'):
 for i in range(5):
    env=dict(os.environ,RMW_IMPLEMENTATION="rmw_cyclonedds_cpp")
    if arm=='single':env['CONTROL']='1'
    if arm in ('group','traced'):env['GROUP']='1'
    if arm=='traced':env['LD_PRELOAD']=os.path.abspath('install/shutdown_trace/lib/libshutdown_trace.so')
    p=subprocess.Popen(['install/shutdown_trace/bin/stop'],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    ready=p.stdout.readline().strip()
    if ready!='ready rmw_cyclonedds_cpp':
        p.kill();raise RuntimeError((ready,p.communicate()))
    time.sleep(.12)
    assert "/opt/ros/lyrical/lib/librclcpp.so" in open(f"/proc/{p.pid}/maps").read()
    assert not any(k in open(f'/proc/{p.pid}/maps').read() for k in ('libagnocast','librmw_agnocast','libcallback_isolated_executor'))
    p.send_signal(signal.SIGINT)
    out,err=p.communicate(timeout=4)
    print(arm,i,p.returncode,err.count('failed to remove registered on_shutdown callback'),flush=True)
    if arm=='traced' or p.returncode:print(err)
