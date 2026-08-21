import json, urllib.request, urllib.parse, time, threading
KEY="R6PYYNEX4CNFAXX4YX3K8W4NXSBGGG4QGJ"
BASE="https://api.etherscan.io/v2/api"
_last=[0.0]; _lock=threading.Lock()
def _throttle():
    with _lock:
        dt=time.time()-_last[0]
        if dt<0.40: time.sleep(0.40-dt)
        _last[0]=time.time()
def call(params):
    params=dict(params); params['apikey']=KEY; params.setdefault('chainid',1)
    url=BASE+"?"+urllib.parse.urlencode(params)
    for attempt in range(6):
        _throttle()
        try:
            req=urllib.request.Request(url, headers={'User-Agent':'audit'})
            r=urllib.request.urlopen(req, timeout=45).read()
            j=json.loads(r)
            res=j.get('result')
            if isinstance(res,str) and 'rate limit' in res.lower():
                time.sleep(1.2); continue
            if isinstance(j.get('message'),str) and 'rate limit' in j.get('message','').lower():
                time.sleep(1.2); continue
            return j
        except Exception as e:
            if attempt==5: raise
            time.sleep(1.5*(attempt+1))
def eth_call(to, data, chainid=1, tag='latest'):
    return call({'module':'proxy','action':'eth_call','to':to,'data':data,'tag':tag,'chainid':chainid}).get('result')
def eth_getstorage(addr, slot, chainid=1):
    return call({'module':'proxy','action':'eth_getStorageAt','address':addr,'position':slot,'tag':'latest','chainid':chainid}).get('result')
def as_addr(h):
    return '0x'+h[-40:] if h and h!='0x' else None
def as_int(h):
    return int(h,16) if h and h!='0x' else None
