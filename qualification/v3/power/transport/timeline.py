"""Join single-topic trace files by the verified order of application samples."""
from pathlib import Path

fields = "sending published wake receiving mapped owner entered returned take taken".split()


def read_traces(tmp, frames, arm, series):
    def read(name):
        lines = (Path(tmp)/(name+".trace")).read_text().splitlines()
        assert len(lines) == frames, (name, len(lines), frames)
        return [list(map(int, line.split())) for line in lines]

    placements = [None]*frames if arm == "client" or series == "light" else read("placement")
    return list(zip(read("send"), read("receive"), placements))


def timeline(rows, tx, rx, arm):
    (_, sending, published), (wake, receiving, mapped), placement = rows
    assert tx[2] <= sending <= published <= tx[10]
    extra = ["native", "", "", "", ""]
    if placement:
        worker, cpu, tid, winner, wake, entered, returned, take, taken = placement
        assert cpu == winner == 5 and worker != rx[7] and tid in (worker, rx[7])
        owner = "worker" if tid == worker else "executor"
        assert mapped <= entered <= rx[12] <= take <= taken <= rx[0]
        if arm == "cie":
            assert rx[12] <= returned <= take
        else:
            assert arm == "events" and owner == "worker"
            returned = ""
        extra = [owner, entered, returned, take, taken]
    elif arm != "client":
        assert sending <= receiving <= mapped <= rx[12] <= rx[0]
        return [sending, published, "", receiving, mapped, "", "", "", "", ""]
    assert sending <= wake <= receiving <= mapped <= rx[0], (sending, wake, receiving, mapped, rx[0])
    return [sending, published, wake, receiving, mapped, *extra]
