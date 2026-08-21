import json, urllib.request, time
def rpc(url, method, params):
    body=json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode()
    for attempt in range(3):
        try:
            req=urllib.request.Request(url, data=body, headers={'Content-Type':'application/json','User-Agent':'audit'})
            r=urllib.request.urlopen(req,timeout=30).read()
            return json.loads(r)
        except Exception as e:
            if attempt==2: return {'error':str(e)[:80]}
            time.sleep(1.5)
