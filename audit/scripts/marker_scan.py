import sys, json; sys.path.insert(0,'audit/scripts')
from pubrpc import rpc
from Crypto.Hash import keccak
def sel(s):
    k=keccak.new(digest_bits=256);k.update(s.encode());return k.hexdigest()[:8]
T="0x3a23F943181408EAC424116Af7b7790c94Cb97a5"
SENT="0x0f34a522ff82151c90679b73211955068fd854f1"
def addr(h): return '0x'+h[-40:] if h and h!='0x' else None
MAIN='https://ethereum-rpc.publicnode.com'
grsel=sel('getRoute(uint32)'); WRAP=b"Invalid wrapper contract".hex()
uniq={}
for rid in range(0,447):
    a=addr(rpc(MAIN,'eth_call',[{'to':T,'data':'0x'+grsel+hex(rid)[2:].rjust(64,'0')},'latest']).get('result'))
    if a: uniq.setdefault(a.lower(),[]).append(rid)
hits=[]; checked=0
for a,rids in uniq.items():
    if a==SENT: continue
    c=rpc(MAIN,'eth_getCode',[a,'latest']).get('result','')
    checked+=1
    if isinstance(c,str) and WRAP in c: hits.append((a,rids))
out={'unique':len(uniq),'checked':checked,'wrapper_hits':hits,'sentinel_routes':sorted(uniq.get(SENT,[]))}
json.dump(out, open('audit/graph/mainnet_marker_scan.json','w'), indent=1)
print(json.dumps(out,indent=1))
