import sys, time

case = sys.argv[1] if len(sys.argv) > 1 else "ok"
if case == "ok":
    print("ok"); sys.exit(0)
if case == "fail":
    print("boom"); sys.exit(1)
if case == "race":
    print("overwrote 3 files"); sys.exit(0)
if case == "slow":
    time.sleep(5); print("late"); sys.exit(0)
if case == "quiet":
    sys.exit(0)
print("unknown", case); sys.exit(3)
