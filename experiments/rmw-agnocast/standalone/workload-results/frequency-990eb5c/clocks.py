"""Check observed frequency and compare the same frames within each pair."""
from pairs import samples
from analyze import write
from statistics import median, quantiles

rows=[]
for tag,frames in samples.items():
    mhz=[int(r['khz'])/1000 for r in frames.values()]
    in_band=sum(3136<=v<=3264 for v in mhz)
    rows.append([tag,len(mhz), in_band,round(min(mhz),1),round(median(mhz),1),round(max(mhz),1)])
write('clocks','tag samples within_2pct_3200 min_mhz median_mhz max_mhz',rows)

out=[]
for mode in ('pinAuto','pinFixed'):
    for trial in ('1','2'):
        base,full=[mode+arm+trial for arm in ('Base','Full')]
        if base not in samples or full not in samples:
            continue
        frames=list(samples[base])
        assert all(samples[base][k]['points']==samples[full][k]['points'] for k in frames)
        for kind in ('all','within1pct'):
            selected=[k for k in frames if kind=='all' or
                      abs(int(samples[full][k]['khz'])/int(samples[base][k]['khz'])-1)<=.01]
            if len(selected)<2:
                continue
            vals=[]
            for metric in ('delivery','cpu','send_tracker','total'):
                a,b=[[float(samples[tag][k][metric]) for k in selected] for tag in (base,full)]
                vals += [round(median(y-x for x,y in zip(a,b)),5),
                         round(quantiles(b,n=100,method='inclusive')[94]-quantiles(a,n=100,method='inclusive')[94],5)]
            out.append([mode+trial,kind,len(selected),*vals])
write('frames','block selection frames delivery_d50 delivery_d95 cpu_d50 cpu_d95 tracker_d50 tracker_d95 total_d50 total_d95',out)
