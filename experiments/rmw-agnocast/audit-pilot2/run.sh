#!/bin/bash
set -e
cd "$(dirname "$0")"
bash ../composition/run.sh shell bash /repo/experiments/rmw-agnocast/audit-pilot2/inside.sh
