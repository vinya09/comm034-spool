"""Reproducible end-to-end timings. Use a fresh label for each run."""
from pathlib import Path
from time import perf_counter
from statistics import median
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import sys
import requests

url, folder, label = sys.argv[1:]
folder = Path(folder)
folder.mkdir(parents=True, exist_ok=True)
rows = []
session = requests.Session()
runtime = session.get(url+"/health", timeout=90).json()
print(runtime["engine"])
def upload(text, name, client=requests):
    t = perf_counter()
    response = client.post(url+"/api/cue", files={"script":(name+".txt",text)},
        data={"check":["words","starts","lengths"]},timeout=90)
    elapsed = round((perf_counter()-t)*1000,2)
    response.raise_for_status()
    r = response.json()
    return r, [name,len(text),r["digest"],r["source"],r["ms"],elapsed]

sentence = b"The lights return tonight. Stage crews welcome local bands. "
raw = label.encode()+b" "+sentence*14300
ms = []
for n in range(6):
    result, row = upload(raw, "copy"+str(n),session)
    if n == 0:
        assert result["source"] == "New", "Choose a fresh label"
        original = result["checks"]
    else:
        assert result["source"]=="Cached" and result["checks"]==original
    rows.append(row+["rename",n,row[-1]])
    ms.append(row[-1])

metrics={"first":ms[0],"repeats":ms[1:],"bytes":len(raw),
         "sequential":[],"parallel":[],"replay":[]}
for trial in range(3):
    for mode in (["sequential","parallel"] if trial%2==0 else ["parallel","sequential"])+["replay"]:
        code = "A" if mode=="sequential" else "B"
        def run(i):
            token = label + code + str(trial) + str(i)
            return upload(token.encode()+b" "+sentence*2100, mode+token)[1]
        start = perf_counter()
        if mode=="sequential":
            current = list(map(run, range(4)))
        else:
            with ThreadPoolExecutor(max_workers=4) as pool:
                current = list(pool.map(run,range(4)))
        elapsed = round(1000*(perf_counter()-start),2)
        assert all(x[3]==("Cached" if mode=="replay" else "New") for x in current)
        metrics[mode].append(elapsed)
        rows.extend([r+[mode,trial,elapsed] for r in current])
with (folder/"measurements.csv").open("w",newline="") as f:
    out = csv.writer(f)
    out.writerow("filename bytes digest origin service_ms request_ms condition round wall_ms".split())
    out.writerows(rows)
metrics.update(runtime=runtime,ratio=ms[0]/median(ms[1:]),
               gain=median(metrics["sequential"])/median(metrics["parallel"]))
(folder/"benchmark.json").write_text(json.dumps(metrics,indent=2))
print(metrics)
