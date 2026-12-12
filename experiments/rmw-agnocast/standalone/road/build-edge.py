"""Use the Release sync fixture's compile and link environment for each adapter."""
from pathlib import Path
import shlex
import subprocess
import sys

overlay = Path(sys.argv[1]) if len(sys.argv) > 1 else None
arms = ("standalone",) if overlay else ("native", "standalone")
for arm in arms:
    base = "universe-pipeline-native" if arm == "native" else "universe-pipeline"
    cmake = (overlay or Path("build", base)) / "obj/universe_sync_benchmark/CMakeFiles"
    target = cmake/"sync_fixture.dir"
    def flags(folder):
        return shlex.split(" ".join(line.split(" = ", 1)[1] for line in
                                    (folder/"flags.make").read_text().splitlines()
                                    if line.startswith("CXX_") and " = " in line))
    args = flags(target)
    assert "-O3" in args
    link = shlex.split((target/"link.txt").read_text())
    libs = link[link.index("-o")+2:]
    sources = [str(Path(__file__).with_name("edge.cpp"))]
    if arm == "standalone":
        args += ["-I" + arg for arg in flags(cmake/"sync_standalone_cie.dir") if "release-cie" in arg]
        prefix = overlay / "install" if overlay else Path("build/standalone/poll-install")
        args += [f"-I{prefix}/rmw_agnocast/include"]
        sources.append("src/agnocast_rmw_loan_probe/cie_benchmark_qos.cpp")
        libs += ["-Wl,-rpath-link," + str(p) for p in Path("build/standalone/release-cie/install").glob("*/lib")]
        libs.insert(0, "build/standalone/release-cie/install/callback_isolated_executor/lib/libcallback_isolated_executor.so")
    subprocess.run([link[0], *args, "-Isrc/universe_sync_benchmark", *sources,
                    "-o", (overlay or Path("build/road")) / ("edge-"+arm), *libs], check=True)
