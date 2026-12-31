import json,re,sys,time,random
from eval import *
rows=[json.loads(l) for l in OUT.open()]
_,_,mm=load(); mm=dict(mm)
if sys.argv[1]=="mmlu":
    for r in rows:
        if r["suite"]=="mmlu" and r["finish"]=="length":
            o=int(r["id"].split("_")[1]); x=mm[o]
            q=x["question"]+"\n"+"\n".join(f"{l}. {c}" for l,c in zip("ABCD",x["choices"]))+"\n\nThink briefly, then end with a line: Answer: <letter>"
            a=chat([{"role":"user","content":q}],600); g=re.findall(r"Answer:\s*\(?([ABCD])\b",a["text"].replace("*",""))
            print(r["id"],"first",r["ok"],repr(r["text"][:45]),"| now",bool(g) and g[-1]=="ABCD"[x["answer"]],a["finish"],a["out"],flush=True)
else:
    for k in range(2):
        f="\n".join(f"Log {i}: service node-{i%37} finished job {i*7919%10007} in {i*31%977} ms with status ok." for i in range(1,161))
        a=chat([{"role":"user","content":f"Run {time.time()}\n{f}\n\nReply with only: ok"}],10); print("prefill",a["prompt"],a["ttft"],"s",round(a["prompt"]/a["ttft"]),"tok/s",flush=True)
