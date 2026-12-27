#!/usr/bin/env python3
"""Builds the KanjiDo website: unpacks KanjiDo.zip and adds the recorded audio."""
import json,os,re,shutil,sys,zipfile
run=sys.argv[1] if len(sys.argv)>1 else 'local'
shutil.rmtree('site',ignore_errors=True); shutil.rmtree('unpacked',ignore_errors=True)
if not os.path.exists('KanjiDo.zip'): sys.exit('KanjiDo.zip is missing. Upload the app zip with exactly this name.')
with zipfile.ZipFile('KanjiDo.zip') as z: z.extractall('unpacked')
found=[d for d,_,f in os.walk('unpacked') if 'index.html' in f and 'app.js' in f]
if not found: sys.exit('KanjiDo.zip does not contain the app (index.html and app.js).')
shutil.move(min(found,key=len),'site')
if not os.path.exists('site/voice.js'): print('::warning::This version of the app has no voice.js, so it cannot play the recordings. Ask for Part A of the voice instructions.')
os.makedirs('site/assets/audio',exist_ok=True)
n=0
if os.path.exists('audio/index.json'):
    for f in os.listdir('audio'):
        if f.endswith(('.mp3','.json','.csv')): shutil.copy(os.path.join('audio',f),'site/assets/audio/'); n+=f.endswith('.mp3')
if os.path.exists('samples.html'): shutil.copy('samples.html','site/'); shutil.copytree('samples','site/samples',dirs_exist_ok=True)
sw=open('site/sw.js',encoding='utf-8').read()
new,k=re.subn(r"(const CACHE=')([^']+)'",lambda m:m[1]+m[2]+'-r'+run+"'",sw,count=1)
if not k: sys.exit('sw.js has no CACHE name.')
open('site/sw.js','w',encoding='utf-8').write(new)
missing=[a for a in json.loads(re.search(r'ASSETS=(\[.*?\]);',new,re.S)[1]) if a!='./' and not os.path.exists(os.path.join('site',a))]
if missing: sys.exit('Files missing from the app: '+', '.join(missing))
print('Website ready. Recordings: %d'%n)
