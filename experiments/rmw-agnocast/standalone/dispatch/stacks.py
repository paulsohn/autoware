"""Compare the same publication and receive boundaries on native and standalone CIE."""
import csv
from collections import defaultdict
from math import ceil
from pathlib import Path
from statistics import mean, median
import sys


def rows(path):
    with path.open() as stream:
        return list(csv.reader(stream))


def events(path):
    return [(name, int(t), int(entry), int(addr)) for name, t, entry, addr in rows(path)]


def trace(base, native, log, latencies):
    reader = events(base.with_suffix('.reader'))
    writer = events(base.with_suffix('.writer'))
    clocks = rows(base.with_suffix('.clocks'))
    dispatch = [list(map(int, line.split()[1:])) for line in log if line.startswith('dispatch ')]
    assert len(clocks) == 60 and len(dispatch) == (0 if native else 60)
    poll = 'epoll' if native else 'ppoll'
    detail = base.parent.name in detailed
    extra = ('signal', 'signalled', 'admitted', 'routes', 'active', 'filtered') if detail else ()
    if base.parent.name in ('pending-timed', 'switch-timed', 'index-timed'):
        extra = (*extra[:4], 'scan', 'scanned', *extra[4:])
    split = base.parent.name in split_batches
    if split:
        extra += ('rmw', 'rcl')
    if base.parent.name in ownership_batches:
        extra += ('result', 'release', 'subs_done', 'other_done', 'released')
    elif base.parent.name in ('index-timed', 'switch-timed', 'pending-timed', 'release-timed', 'scale-timed', 'groups-timed'):
        extra += ('result', 'release', 'released')
    for i, row in enumerate(clocks):
        tx, rx, address = map(int, row)
        assert rx - tx == latencies[i]
        marks = {}
        loan = None
        for name, t, entry, addr in reader:
            if tx <= t <= rx and name in (poll, 'receive', 'ioctl_in', 'ioctl_out',
                                          'create_loan', 'invoke', 'queued', *extra):
                if name in marks:
                    raise ValueError(f'{base} frame {i}: multiple {name} events')
                marks[name] = t
                if name == 'invoke':
                    assert addr == address
                    loan = entry
        wake = marks[poll]
        begin, = [t for name, t, _, addr in writer
                  if name == 'publish_in' and addr == address and tx <= t <= wake]
        end, = [t for name, t, entry, addr in writer
                if name == 'publish_out' and entry == loan and addr == address and t >= begin]
        # The driver signals within the ioctl. The reader may resume before the writer returns.
        stages = [('publish', tx), ('enter', begin), ('wake', wake),
                  ('receive', marks['receive']), ('ioctl', marks['ioctl_in']),
                  ('received', marks['ioctl_out']), ('create', marks['create_loan']),
                  ('invoke', marks['invoke'])]
        if not native:
            stages.append(('queued', marks['queued']))
            stages.extend((name, marks[name]) for name in extra)
            stages.extend(zip(('wait', 'selected', 'execute', 'take', 'taken', 'owner'), dispatch[i], strict=True))
        stages.append(('callback', rx))
        spans = {a + '_' + b: y-x for (a, x), (b, y) in zip(stages, stages[1:])}
        if min(spans.values()) < 0 or sum(spans.values()) != rx - tx:
            raise ValueError(f'{base} frame {i}: inconsistent timestamps {stages}')
        spans.update(total=rx-tx, publish_wake=wake-tx, wake_invoke=marks['invoke']-wake,
                     invoke_callback=rx-marks['invoke'], signal_lower=max(0, wake-end),
                     signal_upper=wake-begin)
        if not native:
            spans['wait_take'] = dispatch[i][3] - dispatch[i][0]
            if base.parent.name in ownership_batches:
                spans['release_released'] = marks['released'] - marks['release']
            if split:
                spans['rcl_wait'] = dispatch[i][0] - marks['rcl']
                spans['filtered_wait'] = dispatch[i][0] - marks['filtered']
                spans['filtered_take'] = dispatch[i][3] - marks['filtered']
            if detail:
                spans['queued_wait'] = dispatch[i][0] - marks['queued']
        if base.parent.name == 'index-timed' and i >= 15:
            # Reject extra wakeups rather than silently omitting readiness work.
            previous = int(clocks[i-1][1])
            checks = [(name, t) for name, t, _, _ in reader
                      if previous < t < tx and name in ('scan', 'scanned')]
            assert [name for name, _ in checks] == ['scan', 'scanned'], (base, i)
            spans['precheck'] = checks[-1][1] - checks[-2][1]
            spans['checks_filter'] = (spans['precheck'] + spans['scan_scanned'] +
                                      spans['active_filtered'])
        if i >= 10:
            yield spans


def stats(samples):
    return [round(v / 1000, 3) for v in
            (median(samples), sorted(samples)[ceil(.95 * len(samples))-1], mean(samples))]


def compare_blocks(samples, schedule):
    """Split samples by the recorded policy and pair adjacent five-frame blocks."""
    if 'publish_wake' in samples:
        samples['wake_callback'] = [
            t - w for t, w in zip(samples['total'], samples['publish_wake'], strict=True)]
        samples['event_scan'] = samples.pop('scan_scanned')
    result = {}
    policies = [('s', 'always'), ('f', 'counter')]
    if 'i' in schedule.lower():
        policies.append(('i', 'index'))
    warmup = len(policies) * 5
    for key in ('publish_wake', 'precheck', 'event_scan', 'active_filtered', 'checks_filter',
                'queued_wait', 'wake_callback', 'total'):
        if key not in samples:
            continue
        # trace() and plain data already discard ten frames. Three-way
        # comparisons discard a complete fifteen-frame cycle instead.
        series = samples[key][-(60 - warmup):]
        blocks = {}
        for code, label in policies:
            values = [v for choice, v in zip(schedule[warmup:].lower(), series, strict=True)
                      if choice == code]
            blocks[label] = [median(values[i:i+5]) for i in range(0, len(values), 5)]
            result[label + '_' + key] = values
        candidate = blocks[policies[-1][1]]
        for _, label in policies[:-1]:
            prefix = 'saved_' if len(policies) == 2 else 'saved_vs_' + label + '_'
            result[prefix + key] = [
                a - b for a, b in zip(blocks[label], candidate, strict=True)]
    return result


ownership_batches = ('ownership-timed', 'events-timed', 'prefetch-timed')
split_batches = ('index-timed', 'switch-timed', 'pending-timed', 'initial', 'direct-timed', 'release-timed', 'scale-timed', 'groups-timed',
                 *ownership_batches)
detailed = ('breakdown', 'self-timed', *split_batches)
output = csv.writer(sys.stdout, lineterminator='\n')
paired_report = all(Path(arg).name.startswith(('switch', 'index')) for arg in sys.argv[1:])
header = ['batch', 'arm', 'round', 'interval', 'samples' if paired_report else 'frames',
          'p50_us', 'p95_us', 'mean_us']
output.writerow(header + (['faster_blocks'] if paired_report else []))


def write_stats(batch, arm, trial, key, values):
    row = [batch, arm, trial, key, len(values), *stats(values)]
    if paired_report:
        row.append(sum(v > 0 for v in values) if key.startswith('saved_') else '')
    output.writerow(row)


orders = defaultdict(dict)
for arg in sys.argv[1:]:
    directory = Path(arg)
    indexed = directory.name in ('index', 'index-timed')
    switching = indexed or directory.name in ('switch', 'switch-load', 'switch-timed')
    untraced = ('index', 'switch', 'switch-load', 'reference', 'scale', 'groups', 'events', 'prefetch', 'pending', 'pending-small',
                'pending-reverse', 'pending-small-reverse')
    if directory.name not in ('pairs', *untraced, *detailed):
        raise ValueError(directory)
    timed = directory.name not in untraced
    scaling = directory.name in ('scale', 'scale-timed', 'groups', 'groups-timed')
    detail = directory.name in detailed
    arms = {
        'index': ('large', 'small', 'busy') if timed else ('large', 'small', 'busy', 'deadline'),
        'switch-load': ('deadline',),
        'switch': ('large', 'small', 'busy'),
        'self': ('base', 'skip'),
        'direct': ('control-timed', 'direct-timed'),
        'release': ('release-timed', 'release-direct-timed'),
        'scale': ('n0', 'n8', 'n32', 'n64'),
        'groups': ('shared', 'split'),
        'ownership': ('n0', 'n64'),
        'events': ('defaults', 'quiet'),
        'prefetch': ('original', 'hint'),
        'pending': ('stock', 'fast'),
        'pending-small': ('stock', 'fast'),
    }.get(directory.name.removesuffix('-timed').removesuffix('-reverse'),
          ('separate',) if detail else ('native_separate', 'separate'))
    rounds = 6 if directory.name in ('pairs', 'reference', 'switch', 'switch-load') else 4
    if indexed:
        rounds = 3 if timed else 6
    for arm in arms:
        pooled = defaultdict(list)
        for trial in range(1, rounds + 1):
            base = directory / f'{arm}-10hz-{trial}'
            log = base.with_suffix('.log').read_text().splitlines()
            cpp = 'control-timed' if timed else 'control'
            if switching:
                cpp = 'release-timed' if timed else 'control'
                count = 0 if arm == 'small' else 64
                assert log.count(f'idle_subscriptions={count}') == 1
                assert log.count(f'idle_handlers={count*2}') == 1
                assert 'Verified benchmark libraries: librmw_agnocast.so' in log
                schedule, = [line.split('=')[1] for line in log if line.startswith('scan_choices=')]
                order = 'sssssfffff' if trial % 2 else 'fffffsssss'
                if indexed:
                    permutation = ('sfi', 'fis', 'isf', 'sif', 'ifs', 'fsi')[trial-1]
                    order = ''.join(code * 5 for code in permutation)
                assert schedule.lower() == order * (60 // len(order)), base
                if arm == 'deadline':
                    traffic, = [line for line in log if line.startswith('deadline_callbacks=')]
                    calls, misses = (int(item.split('=')[1]) for item in traffic.split())
                    assert 100 <= calls <= misses
                else:
                    measured = schedule[len(order):]
                    expected = measured.upper() if arm == 'busy' else measured.lower()
                    assert measured == expected, base
            if directory.name.startswith('pending'):
                count = 0 if directory.name.startswith('pending-small') else 64
                assert log.count(f'idle_subscriptions={count}') == 1
                assert log.count(f'idle_handlers={2*count}') == 1
                assert 'Verified benchmark libraries: librmw_agnocast.so' in log
                cpp = 'release-timed' if timed else 'control'
            if scaling:
                if arm in ('shared', 'split'):
                    assert log.count('idle_subscriptions=65') == log.count('layout=' + arm) == 1
                else:
                    assert log.count('idle_subscriptions=' + arm[1:]) == 1
                cpp = 'release-timed' if timed else 'control'
            if directory.name in ('events', 'events-timed'):
                assert log.count('idle_subscriptions=64') == 1
                assert log.count('idle_handlers=' + ('128' if arm == 'defaults' else '0')) == 1
            if directory.name in ownership_batches:
                cpp = 'ownership-timed'
                idle = 0 if arm == 'n0' else 64
                if directory.name == 'ownership-timed':
                    assert log.count(f'idle_subscriptions={idle}') == 1
                handlers = 0 if arm == 'quiet' else idle * 2
                live = 13 + idle + handlers
                expected = (f'ownership subs={1+idle} waitables={5+handlers} events={4+handlers} '
                            f'associated=0 live={live} unique={live}')
                assert log.count(expected) == 1, base
            if directory.name in ('prefetch', 'prefetch-timed'):
                assert log.count('idle_subscriptions=64') == 1
                if arm == 'hint':
                    cpp = directory.name
            if arm.endswith('-timed'):
                cpp = arm
            assert any(f'librclcpp.so => /ws/build/dispatch/{cpp}/' in line for line in log)
            if timed:
                hooks = '/ws/build/dispatch/stacks/detail' if detail else '/ws/build/dispatch/stacks'
                if directory.name in split_batches:
                    hooks = '/ws/build/dispatch/stacks/return'
                if directory.name == 'pending-timed':
                    folder = 'baseline' if arm == 'stock' else 'pending'
                    hooks = f'/ws/build/dispatch/pending/{folder}-timed'
                if switching:
                    folder = 'index' if indexed else 'switch'
                    hooks = f'/ws/build/dispatch/{folder}/timed'
                if arm == 'skip':
                    hooks = '/ws/build/dispatch/stacks/skip'
                assert any(f'libagnocast.so => {hooks}/libagnocast.so' in line for line in log)
            assert any(line.startswith('Minimum host MemAvailable') for line in log)
            assert abs(float(base.with_suffix('.rate').read_text()) - 10) < .5
            assert rows(Path(f'{base}-resources.csv'))[1][0] == '60'
            frames = rows(base.with_suffix('.csv'))
            assert [int(i) for i, _ in frames] == list(range(60))
            latencies = [int(t) for _, t in frames]
            samples = defaultdict(list)
            if timed:
                for spans in trace(base, arm == 'native_separate', log, latencies):
                    for key, value in spans.items():
                        samples[key].append(value)
            else:
                samples['total'] = latencies[10:]
            if switching:
                samples = compare_blocks(samples, schedule)
            for key, values in samples.items():
                count = 15 if indexed else 25
                if key.startswith('saved_'):
                    count //= 5
                assert len(values) == (count if switching else 50)
                write_stats(directory.name, arm, trial, key, values)
                pooled[key].extend(values)
        for key, values in pooled.items():
            write_stats(directory.name, arm, 'pooled', key, values)

        if directory.name.startswith('pending') and not timed:
            size = directory.name.removesuffix('-reverse')
            orders[size, arm][directory.name] = pooled['total']

# Combine the two starting orders from frame samples, never from per-run percentiles.
for (size, arm), batches in orders.items():
    if len(batches) == 2:
        values = batches[size] + batches[size + '-reverse']
        output.writerow([size + '-both', arm, 'pooled', 'total', len(values), *stats(values)])
