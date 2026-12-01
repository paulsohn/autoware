"""Redirect the explicit export destination in a private gateway script copy."""
from pathlib import Path
import shutil
import sys

installed, build = map(Path, sys.argv[1:3])
traced = sys.argv[3:] == ["trace"]
dest = build / ("cpp-destination-trace" if traced else "cpp-destination")
dest.mkdir(exist_ok=True)
script = installed.read_text()
site = "    import rclpy\n"
assert script.count(site) == 1
program = str(build.resolve() / ("export_destination_trace" if traced else "export_destination"))
snippet = f"""    if role == "destination" and args.direction == "export" and args.type != "?":
        os.execv({program!r}, [{program!r}, args.type, args.destination, str(args.depth),
                 args.output_reliability, "always" if args.always_on else "lazy"])
"""
# exec preserves stdin, but Python marks newly created descriptors close-on-exec by default.
# The supervisor explicitly passes the inherited readiness descriptor to this process.
copy = dest / "topic_gateway"
copy.write_text(script.replace(site, snippet + site))
copy.chmod(0o755)
for name in ("gateway_config.py", "gateway_discovery.py"):
    shutil.copyfile(installed.parent / name, dest / name)
