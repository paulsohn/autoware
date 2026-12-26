"""Exercise capacity changes and overlapping loans separately from timing."""
from pathlib import Path
import shutil
import subprocess

build=Path(__file__).resolve().parents[3]/"build"
probe=build/"ownership-vary"
probe.mkdir()
for name in ("env","build","compile"):
    shutil.copy2(build/"ownership-probe"/name,probe/name)
subprocess.run(["cp","-a","--reflink=auto",build/"ownership-probe/ws",probe],check=True)
payload=probe/"ws/payload"
cmake=payload/"CMakeLists.txt"
cmake.write_text(cmake.read_text().replace("IN ITEMS trajectory lane path","IN ITEMS trajectory").replace("set(arms native)","set(arms)"))
p=payload/"sample.cpp"
s=p.read_text()
s=s.replace('  add(m.points.data());','''  add(m.points.data());
  row.push_back(m.points.size());
  row.push_back(m.points.capacity());''')
s=s.replace('  auto send=', '''  const int counts[]={128,128,4096,4096,1,1,0,0,128,128,128,128};
  require(frames==12);
  auto send=''')
s=s.replace('    auto loan=pub->borrow_loaned_message();\n#ifdef NATIVE','''    const int size=counts[i];
    std::optional<decltype(pub->borrow_loaned_message())> held;
    if (i==10) held.emplace(pub->borrow_loaned_message());
    auto loan=pub->borrow_loaned_message();
#ifdef NATIVE''')
s=s.replace('    if(incoming) value=*incoming;', '''    if(i==11) {
      std::thread other([&]{fill(value,i,size);});
      other.join();
    } else if(incoming) value=*incoming;''')
s=s.replace('verify(*msg,count,size)','verify(*msg,count,counts[count])').replace('verify(*previous,count-1,size)','verify(*previous,count-1,counts[count-1])').replace('verify(*previous,frames-1,size)','verify(*previous,frames-1,counts[frames-1])')
p.write_text(s)
subprocess.run(["bash","build"],cwd=probe,check=True,stdout=(probe/"compile.log").open("w"),stderr=subprocess.STDOUT)
run=build/"vary-run"
run.mkdir()
s=(build/"ownership-run/run").read_text()
s=s.replace("ownership-probe","ownership-vary").replace("ownership-","variation-").replace("variation-vary","ownership-vary").replace("base route reserve native;;","base route reserve;;")
(run/"run").write_text(s)
s=(build/"ownership-run/measure.py").read_text()
s=s[:s.index('                    assert len(src)')]+'''                    root_same=int(src[0]==dst[0])
                    assert src[3]==dst[3]
                    expected=(arm=="route" and i not in (6,7,11)) or (arm=="reserve" and i in (1,3,4,5,9,11))
                    assert root_same==expected,(arm,i,src,dst)
                    if expected: assert src==dst
                    elif src[3]: assert src[2]!=dst[2]
                    print(i,src[3],src[4],dst[4],root_same,file=evidence)

run("trajectory",128,50)
'''
(run/"measure.py").write_text(s)
subprocess.run(["bash","vary-run/run","smoke"],cwd=build,check=True,stdout=(probe/"smoke.log").open("w"))
