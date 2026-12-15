set -eu
x=build/early/generic/placement-990eb5c
bash "$x/build.sh"
bash "$x/run.sh" base:pinBase1:pin full:pinFull1:pin full:freeFull1:free base:freeBase1:free \
  base:freeBase2:free full:freeFull2:free full:pinFull2:pin base:pinBase2:pin
cd "$x"
python3 pairs.py
python3 counts.py
python3 stages.py
