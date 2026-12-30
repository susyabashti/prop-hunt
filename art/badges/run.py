import sys, importlib, time; from kit import *
mod, size, samples, out, *ids = sys.argv[1:]; m = importlib.import_module(mod); t = time.time()
for i in ids: reset(); (m.level(int(i)) if i.isdigit() else m.draw(i)); shoot(f'{out}/{mod}-{i}.png', int(size), int(samples), m.SCALE); finish(f'{out}/{mod}-{i}.png')
print(round(time.time() - t, 1), 's for', len(ids))
