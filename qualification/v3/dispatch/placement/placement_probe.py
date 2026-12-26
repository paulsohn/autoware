"""Path-only placement controls. The runner passes one layout per launch block."""
import csv
import os
from pathlib import Path

# Each treatment appears once per position and follows every other treatment
# once. Bracket the four treatments with a duplicate baseline at alternate ends.
order = (("base", "ros", "both", "wake"),
         ("ros", "wake", "base", "both"),
         ("wake", "both", "ros", "base"),
         ("both", "base", "wake", "ros"))


class Placement:
    def __init__(self, series, run):
        self.traced = series not in ("fixed", "mirror")
        self.series = series
        self.run = int(run) - 1
        self.tx = 10 if series == "mirror" else 4
        self.second_cache = (self.run % 4) in (1, 2)
        cores = (11, 12) if self.second_cache else (5, 6)
        self.row = self.run // 2
        self.rx, self.worker = cores[::(-1 if self.row in (1, 2) else 1)]
        self.split_worker = self.worker
        if series != "split":
            self.worker = self.rx
        print("publisher, executor, worker", self.tx, self.rx, self.worker, flush=True)

    def schedule(self, launch):
        if self.series == "cross":
            # Mirror both launch order and the within-launch selector.
            variants = ["apart", "same_ros", "apart_ros", "same"]
            for arm in variants[self.row:] + variants[:self.row]:
                self.worker = self.split_worker if arm.startswith("apart") else self.rx
                launch("cie", arm, "path")
            return
        arms = list(order[self.row])
        arms.insert(0 if self.row % 2 == self.second_cache else 4, "repeat")
        events = ["base", "ros"]
        if self.row % 2:
            events.reverse()
        groups = [("cie", arms), ("events", events)]
        if (self.row in (0, 3)) == self.second_cache:
            groups.reverse()
        for executor, variants in groups:
            for arm in variants:
                launch(executor, arm, "path")

    def libraries(self, receiver, arm):
        libs = {}
        if arm in ("ros", "both") or arm.endswith("_ros"):
            libs["rclcpp"] = "/candidate"
        wake = arm in ("wake", "both")
        if self.traced:
            libs["rmw_agnocast"] = "/trace-wake" if wake else "/trace-base"
            receiver["WORKER_CPU"] = str(self.worker)
            if self.series == "cross":
                libs["rmw_agnocast"] = "/trace-cross"
                self.invert = (self.row % 2 == self.second_cache) ^ arm.endswith("_ros")
                if self.invert:
                    receiver["INVERT"] = "1"
        elif wake:
            libs["rmw_agnocast"] = "/wake"
        return libs

    def spawn(self, popen, stage, *args, **kwargs):
        mask = os.sched_getaffinity(0)
        try:
            os.sched_setaffinity(0, {self.rx if stage else self.tx})
            return popen(*args, **kwargs)
        finally:
            os.sched_setaffinity(0, mask)

    def record(self, f, tmp, read):
        w = csv.writer(f)
        fields = "start publish sent admitted arrived executor_cpu worker_cpu owner polled entered returned take"
        if self.series == "cross":
            fields += " last_poll treatment eligible deferred"
        w.writerow(fields.split())
        if self.traced:
            trace = read("placement.trace")
        else:
            assert not any(Path(tmp).glob("*.trace"))
            trace = [None] * len(read("bench_0"))
        for index, (tx, rx, row) in enumerate(zip(read("bench_0"), read("bench_1"), trace)):
            start, pub = tx[1:3]
            arrived = rx[0]
            sent, admitted = rx[11:13]
            assert tx[4] == rx[3] and tx[6] == rx[5]
            assert start <= pub <= sent <= admitted <= arrived
            assert rx[8] == self.rx, (rx[8], self.rx)
            detail = ["unknown", 0, 0, 0, 0]
            if row:
                worker, cpu, tid, winning_cpu, poll, entered, returned, take, *extra = row
                assert cpu == self.worker and worker != rx[7]
                assert tid in (worker, rx[7])
                assert winning_cpu == (self.worker if tid == worker else self.rx)
                assert sent <= poll <= entered <= admitted <= take <= arrived, (row, rx)
                if returned:
                    assert admitted <= returned <= take
                else:
                    assert tid == worker
                detail = ["worker" if tid == worker else "executor", poll, entered, returned, take]
                if self.series == "cross":
                    last_poll, treatment, eligible, deferred = extra
                    assert treatment == ((index % 4 in (1, 2)) ^ self.invert)
                    assert not deferred or (eligible and treatment)
                    assert not eligible or sent <= last_poll <= returned
                    detail.extend(extra)
            w.writerow([start, pub, sent, admitted, arrived, self.rx, self.worker, *detail])
