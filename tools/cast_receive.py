"""Assemble the maintainer's selected public model files. No publication or replacement."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import urllib.error
import zlib

repo = os.environ['GITHUB_REPOSITORY']
tag = os.environ['RELEASE_TAG']
store = Path('dist')
cache = Path('parts')

def download(ref):
    url = f'https://api.github.com/repos/{repo}/git/blobs/{ref}'
    headers = {
        'Authorization':'Bearer '+os.environ['GH_TOKEN'],
        'Accept':'application/vnd.github.raw+json',
        'User-Agent':'Multiple-Universe-release'
    }
    for attempt in range(4):
        request = urllib.request.Request(url,headers=headers)
        try:
            with urllib.request.urlopen(request,timeout=50) as reply:
                data = reply.read()
            return data
        except urllib.error.HTTPError as error:
            if error.code not in (502,503,504,429) or attempt==3:
                raise
            print('Transient response',error.code,flush=True)
            time.sleep(int(error.headers.get('retry-after',5)))
    raise RuntimeError('Incomplete download')

def fetch(item):
    ref,size = item
    data = download(ref)
    if len(data)!=size:
        raise ValueError((ref,len(data),size))
    (cache/ref).write_bytes(data)

def assemble():
    manifest = json.loads(download(os.environ['MANIFEST']))
    cache.mkdir(exist_ok=True)
    store.mkdir(exist_ok=True)
    required = {p['ref']:p['n'] for spec in manifest for step in spec['steps'] for p in step['parts']}
    print('Files',len(manifest),'segments',len(required),flush=True)
    with ThreadPoolExecutor(4) as workers:
        for i,_ in enumerate(workers.map(fetch,required.items())):
            if i%80==79:
                print(i+1,'segments received',flush=True)
    for spec in manifest:
        name = spec['filename']
        if not re.fullmatch(r'(?:[a-z]+\.(?:glb|vrm|blend)|high-[a-z]+\.blend)',name):
            raise ValueError(name)
        dest = store/('mu13-'+name)
        with dest.open('wb') as output:
            for step in spec['steps']:
                raw=b''.join((cache/p['ref']).read_bytes() for p in step['parts'])
                output.write(zlib.decompress(raw) if step['deflate'] else raw)
        size=dest.stat().st_size
        if size!=spec['size']:
            raise ValueError((dest,size,spec['size']))
        print(dest,size,flush=True)

def upload():
    info = json.loads(subprocess.check_output(['gh','release','view',tag,'--json','isDraft,assets']))
    if not info['isDraft']:
        raise RuntimeError('The draft has already been published.')
    known={a['name']:a['size'] for a in info['assets'] if a['state']=='uploaded'}
    for file in sorted(store.iterdir()):
        if file.name in known:
            if known[file.name]!=file.stat().st_size:
                raise ValueError('An existing file has different size: '+file.name)
            continue
        subprocess.run(['gh','release','upload',tag,str(file)],check=True)
        print('Attached',file.name,file.stat().st_size,flush=True)

if __name__=='__main__':
    if 'upload' in sys.argv:
        upload()
    else:
        assemble()
