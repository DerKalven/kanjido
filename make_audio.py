#!/usr/bin/env python3
"""Records Japanese audio for KanjiDo with VOICEVOX (free, runs on your computer).

Before you start: install VOICEVOX from https://voicevox.hiroshiba.jp , open it and leave it open.
Then:   python -m pip install lameenc
  python make_audio.py voices                       list all voices and their numbers
  python make_audio.py samples                      make samples.html, to compare voices
  python make_audio.py make --voice 8 --level N5    record one level (N5, N4, N3, N2, N1, EXTRA)
You can stop and run it again. It continues where it stopped.
"""
import argparse,csv,hashlib,json,os,re,sys,time,unicodedata,urllib.error,urllib.parse,urllib.request,wave,io
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(HERE,'audio'); HOST='http://127.0.0.1:50021'
LEVELS=['N5','N4','N3','N2','N1','EXTRA']
SAMPLES=['今日は休みです。','学校はどこですか。','がっこう、せんせい、ともだち。']
WANTED=['四国めたん','春日部つむぎ','九州そら','青山龍星','玄野武宏','冥鳴ひまり','No.7']

def call(path,params=None,body=None,method='POST'):
    url=HOST+path+('?'+urllib.parse.urlencode(params) if params else '')
    data=json.dumps(body).encode() if body is not None else (b'' if method=='POST' else None)
    req=urllib.request.Request(url,data=data,method=method,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=120) as r: return r.read()
def styles():
    try: raw=json.loads(call('/speakers',method='GET'))
    except (urllib.error.URLError,OSError): sys.exit('VOICEVOX is not open. Open the VOICEVOX app, wait until it is ready, and try again.')
    found=[(s['id'],p['name'],s['name']) for p in raw for s in p['styles'] if s.get('type','talk') in('talk','streaming_talk')]
    if not found: sys.exit('VOICEVOX gave no speaking voices. Style types received: '+', '.join(sorted({str(s.get('type')) for p in raw for s in p['styles']}) or ['none']))
    return found

ROWS={v:s for v,s in zip('アイウエオ',['アカサタナハマヤラワガザダバパァャヮ','イキシチニヒミリギジヂビピィ','ウクスツヌフムユルグズヅブプゥュヴ','エケセテネヘメレゲゼデベペェ','オコソトノホモヨロヲゴゾドボポォョ'])}
def vowel(c): return next((v for v,s in ROWS.items() if c in s),'')
def norm(t):
    """One spelling for one sound: きょう, キョオ and キョー become the same."""
    t=unicodedata.normalize('NFKC',t); t=''.join(chr(ord(c)+96) if 'ぁ'<=c<='ゖ' else c for c in t)
    t=re.sub('[^ァ-ヶー]','',t).translate(str.maketrans('ヂヅヲ','ジズオ')); out=''
    for c in t:
        v=vowel(out[-1]) if out else ''
        if c=='ー': c=v
        elif c=='ウ' and v=='オ': c='オ'
        elif c=='イ' and v=='エ': c='エ'
        out+=c
    return out
def spoken(q): return norm(''.join(m['text'] for a in q['accent_phrases'] for m in a['moras']))
def query(text,voice): return json.loads(call('/audio_query',{'text':text,'speaker':voice}))
def plan(row,voice):
    """Returns the VOICEVOX query and a note when the reading was corrected or needs a person."""
    kind,text=row[1],row[2]
    if kind=='w':
        q=query(text,voice)
        if spoken(q)==norm(row[3]): return q,''
        q=query(row[3],voice); return q,'corrected' if spoken(q)==norm(row[3]) else 'CHECK'
    q=query(text,voice); word,reading=row[3],row[4]
    if norm(reading) in spoken(q): return q,''
    q=query(text.replace(word,reading),voice); return q,'corrected' if norm(reading) in spoken(q) else 'CHECK'
def mp3(q,voice,slow):
    q.update(speedScale=slow,prePhonemeLength=.08,postPhonemeLength=.12,outputStereo=False)
    raw=call('/synthesis',{'speaker':voice},q); w=wave.open(io.BytesIO(raw)); pcm=w.readframes(w.getnframes())
    try: import lameenc
    except ImportError: sys.exit('Run this first:  python -m pip install lameenc')
    e=lameenc.Encoder(); e.set_bit_rate(48); e.set_in_sample_rate(w.getframerate()); e.set_channels(w.getnchannels()); e.set_quality(2)
    if hasattr(e,'silence'): e.silence()
    return bytes(e.encode(pcm)+e.flush())
def save(path,data):
    with open(path+'.part','wb') as f: f.write(data)
    os.replace(path+'.part',path)

def samples():
    d=os.path.join(HERE,'samples'); os.makedirs(d,exist_ok=True); rows=[]
    for i,name,style in styles():
        if name not in WANTED or style not in('ノーマル','ふつう','アナウンス'): continue
        cells=''
        for n,t in enumerate(SAMPLES):
            f='%d-%d.mp3'%(i,n); save(os.path.join(d,f),mp3(query(t,i),i,.95)); cells+='<p>%s<br><audio controls src="samples/%s"></audio></p>'%(t,f)
        rows.append('<section><h2>Voice %d: %s (%s)</h2>%s</section>'%(i,name,style,cells)); print('Voice',i,name,style)
    if not rows: sys.exit('No voice samples were made. Voices available: '+', '.join(sorted({n for _,n,_ in styles()})))
    with open(os.path.join(HERE,'samples.html'),'w',encoding='utf-8') as f: f.write('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>KanjiDo voices</title><body style="font:18px sans-serif;max-width:600px;margin:20px auto">'+''.join(rows))
    print('Open samples.html and choose a voice number.')
def make(voice,level,slow,limit,replace=False,minutes=0):
    who=next((s for s in styles() if s[0]==voice),None)
    if not who: sys.exit('This voice number does not exist. Run: python make_audio.py voices')
    with open(os.path.join(HERE,'audio-list.json'),encoding='utf-8') as f: todo=[r for r in json.load(f) if r[0]==level]
    os.makedirs(OUT,exist_ok=True); ip=os.path.join(OUT,'index.json'); index={'v':1,'voice':voice,'credit':'VOICEVOX:'+who[1],'files':{}}
    if os.path.exists(ip):
        with open(ip,encoding='utf-8') as f: old=json.load(f)
        if old['voice']!=voice and replace:
            for f in os.listdir(OUT): os.remove(os.path.join(OUT,f))
            print('New voice: the old recordings were deleted.')
        elif old['voice']!=voice: sys.exit('The audio folder has voice %s. Delete the folder to start again with another voice.'%old['voice'])
        else: index=old
    def write(): save(ip,json.dumps(index,ensure_ascii=False,separators=(',',':')).encode())
    cp=os.path.join(OUT,'check-readings.csv'); new=not os.path.exists(cp); bad=fix=0; start=time.time(); todo=todo[:limit or None]
    with open(cp,'a',encoding='utf-8-sig' if new else 'utf-8',newline='') as c:
        out=csv.writer(c)
        if new: out.writerow(['result','text','expected reading','file'])
        for n,r in enumerate(todo,1):
            key=r[2]+'|'+r[3] if r[1]=='w' else r[2]; name=hashlib.sha1(('%d:'%voice+key).encode()).hexdigest()[:14]
            if index['files'].get(key)==name and os.path.exists(os.path.join(OUT,name+'.mp3')): continue
            if minutes and time.time()-start>minutes*60: print('Time limit. Run it again to continue.'); break
            q,note=plan(r,voice); save(os.path.join(OUT,name+'.mp3'),mp3(q,voice,slow)); index['files'][key]=name
            if note: out.writerow([note,r[2],r[-1],name+'.mp3']); c.flush(); bad+=note=='CHECK'; fix+=note!='CHECK'
            if n%25==0: write(); print('%d of %d (%d min)'%(n,len(todo),(time.time()-start)/60))
    write(); mb=sum(os.path.getsize(os.path.join(OUT,f)) for f in os.listdir(OUT))/1e6
    print('Recorded in total: %d.'%len(index['files'])); print('Finished: %d items in the list for %s. Audio folder: %.1f MB. Readings corrected: %d. To check by ear: %d (check-readings.csv).'%(len(todo),level,mb,fix,bad))
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('command',choices=['voices','samples','make']); a.add_argument('--voice',type=int); a.add_argument('--level',choices=LEVELS,default='N5'); a.add_argument('--speed',type=float,default=.92); a.add_argument('--limit',type=int,default=0); a.add_argument('--replace',action='store_true'); a.add_argument('--minutes',type=int,default=0); a.add_argument('--host'); x=a.parse_args(); HOST=x.host or HOST
    if x.command=='voices':
        for s in styles(): print(*s)
    elif x.command=='samples': samples()
    elif x.voice is None: sys.exit('Add the voice number, for example --voice 8')
    else: make(x.voice,x.level,x.speed,x.limit,x.replace,x.minutes)
