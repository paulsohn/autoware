from pathlib import Path
p = Path('rmw_agnocast/src/context.cpp')
s = p.read_text()
old = 'if (subs->subscriber_count == 1 && (!timeout || timeout->sec || timeout->nsec)'
new = '''if (subs->subscriber_count == 1 && (!services || !services->service_count) &&
            (!clients || !clients->client_count) && (!timeout || timeout->sec || timeout->nsec)'''
assert s.count(old)==1
p.write_text(s.replace(old,new))
