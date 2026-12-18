#!/usr/bin/env python3
# Writes the 18 Dec run configs into /srv/qwen4 (no pictures, the serving file in models-abl, cards 0,1 of the two passed in).
import json
D="/srv/qwen4/"
s=json.load(open(D+"profile-abl.json"))
for k in ("FNX_DFLASH2","FNX_ARENA_RESERVE_MIB"): s["env"].pop(k,None)
s.pop("vision",None); s["args"]=[a for a in s["args"] if a!="--vision"]
json.dump(s,open(D+"p18-split-nodraft.json","w"),indent=1)
def q4e(env,batch):
    a=["--native","/data/models-abl/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf","--mtp","nextn","--draft-vocab",
       "/opt/scream/engine/data/draft_vocab_sl.bin","--max-context","786432","--spec","2","--lookup","15",
       "--conversation-cache-mib","0"]+(["--batch","4"] if batch else [])
    return {"tokenizer":"/data/prep/tokenizer","model_name":"qwen4-35b-a3b-ud-q4_k_xl","family":"qwen4","port":8080,
            "gpu":"0,1","drafting":"mtp","lib_dirs":[],"exe":"/opt/scream/engine-q4e/build/q4e",
            "cwd":"/opt/scream/engine-q4e","log":"/data/logs/q4e.log","args":a,"env":env}
common={"Q4E_KV_MIN_CACHE":"20480","Q4E_PF_HCSPLIT":"1","Q4E_PF_TSKIP":"1","Q4E_PF_GDNSIDE":"2","Q4E_SELR":"2","Q4E_PF_QSA2":"1"}
one=dict(common,Q4E_KV_KEEP_TIER_MIB="1870",Q4E_PF_CHUNK="4096")
P={"p18-q4e-one":q4e(one,False),
   "p18-q4e-one-noqsa2":q4e({k:v for k,v in one.items() if k!="Q4E_PF_QSA2"},False),
   "p18-q4e-four":q4e(dict(common,Q4E_SLOT_CTX="32768,8192",Q4E_KV_KEEP_TIER_MIB="1400"),True),
   "p18-q4e-16k":q4e(dict(common,Q4E_SLOT_CTX="16384",Q4E_KV_KEEP_TIER_MIB="1500"),True),
   "p18-q4e-32k":q4e(dict(common,Q4E_SLOT_CTX="32768",Q4E_KV_KEEP_TIER_MIB="1500"),True)}
for n,p in P.items(): json.dump(p,open(D+n+".json","w"),indent=1)
print("wrote",1+len(P),"profiles")
