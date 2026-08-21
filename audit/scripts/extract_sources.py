import json, os, sys
raw = json.load(open('/tmp/src_raw.json'))
r = raw['result'][0]
src = r['SourceCode']
outdir = sys.argv[1]
os.makedirs(outdir, exist_ok=True)
# Etherscan wraps standard-json in extra {{ }}
if src.startswith('{{') and src.endswith('}}'):
    src = src[1:-1]
try:
    obj = json.loads(src)
    sources = obj.get('sources', obj)
except Exception as e:
    # single-file
    sources = {r['ContractName']+'.sol': {'content': r['SourceCode']}}
count=0
for path, v in sources.items():
    content = v['content'] if isinstance(v, dict) else v
    full = os.path.join(outdir, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full,'w').write(content)
    count+=1
print(f"wrote {count} files to {outdir}")
# also dump settings
if 'settings' in json.loads(src) if False else False:
    pass
