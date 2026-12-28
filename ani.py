#!/usr/bin/python3
import os,re,requests,subprocess
from pathlib import Path
import sys,shutil
WIN=os.name=='nt'
root=Path(__file__).resolve().parent
home=Path.home()
cli=root/'vendor/ani-cli'
state=Path(os.getenv('LOCALAPPDATA',home))/'Ani' if WIN else Path(os.getenv('XDG_STATE_HOME',home/'.local/state'))/'ani-cli'
hist=Path(os.getenv('ANI_CLI_HIST_DIR',state))/'ani-hsts'
cache=state/'covers' if WIN else home/'.cache/ani-gui'
def shell():
    if not WIN:return 'sh'
    paths=[Path(os.getenv('ProgramFiles','C:/Program Files'))/'Git', Path(os.getenv('LOCALAPPDATA',home))/'Programs/Git']
    git=shutil.which('git')
    if git:paths.insert(0,Path(git).parent.parent)
    for path in paths:
        exe=path/'bin/bash.exe'
        if exe.is_file():return str(exe)
    raise ValueError('Install Git for Windows and reopen your terminal.')
cache.mkdir(exist_ok=True,parents=True)
def bookmark(k,ep):
    if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',ep):raise ValueError('Invalid episode')
    return hist.parent/'positions'/str(int(k))/ep
def position(k,ep):
    try:
        t=float(bookmark(k,ep).read_text(encoding='utf-8'))
        if 0<=t<1e9:return t
    except (ValueError,OSError):pass
    return None
def stamp(t):
    h,m=divmod(int(t)//60,60)
    return (f'{h}:' if h else '')+f'{m:02}:{int(t)%60:02}'
def playback(k,ep,restart=False):
    path=bookmark(k,ep)
    path.parent.mkdir(parents=True,exist_ok=True)
    flags=os.getenv('ANI_CLI_PLAYER_FLAGS','')+' --no-resume-playback --hr-seek=yes'
    t=position(k,ep)
    if t and not restart:flags+=f' --start={t:.6f}'
    return dict(ANI_SCRIPT=(root/'resume.lua').as_posix(),ANI_PYTHON=sys.executable,ANI_BOOKMARK=str(path),ANI_CLI_PLAYER_FLAGS=flags)
def backend(action,**kw):
    if action=='play':
        kw['ANI_NEXT_HELPER']=str(Path(__file__).resolve())
        kw['ANI_BASE_FLAGS']=os.getenv('ANI_CLI_PLAYER_FLAGS','')
        kw.update(playback(kw['ADDR'].split(':')[0],kw['EP_GUI'],kw.pop('restart',False)))
    src,sep,_=cli.read_text(encoding='utf-8').partition('# searching\n')
    if not sep: raise ValueError('Incompatible ani-cli version')
    cmd={'search':'miruro_search "$TERM_QUERY"','eps':'miruro_episodes "$ADDR"',
         'play':'anime_id="$ADDR"; anime_title="$NAME_GUI"; ep_no="$EP_GUI"; ep_list="$EPS_GUI"; menu_program=fzf; play'}[action]
    if action=='play' and not shutil.which('mpv'):
        raise ValueError('Install mpv and add it to PATH.')
    src=src.replace('nohup $player_function --referrer=', 'nohup $player_function --script="$ANI_SCRIPT" --referrer=')
    env={**os.environ,**kw,'TERM':'xterm','ANI_CLI_PLAYER':'mpv','ANI_CLI_MENU':'grep',
         'ANI_CLI_NO_DETACH':'0','ANI_CLI_HIST_DIR':hist.parent.as_posix()}
    prelude='tput() { :; }\n'
    if WIN:
        prelude+='export PATH="/usr/bin:/mingw64/bin:$PATH"\nexport ANI_CLI_HIST_DIR="$(cygpath -u "$ANI_CLI_HIST_DIR")"\n'
    p=subprocess.run([shell(),'-s'],input=(prelude+src+'\n'+cmd+'\n').encode(),capture_output=True,timeout=60,env=env,
                     creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0)
    p.stdout=p.stdout.decode('utf-8','replace')
    if p.returncode: raise ValueError('ani-cli could not '+action+'. Check your connection or try another episode.')
    return [s for s in p.stdout.splitlines() if s and '\x1b' not in s]
def seasons(start):
    query="""query($ids:[Int]){Page(perPage:5){media(id_in:$ids,type:ANIME){
    id relations{edges{relationType node{id type isAdult format status startDate{year month day}
    title{english romaji} coverImage{large} episodes}}}
    title{english romaji} coverImage{large} episodes format status startDate{year month day}
    }}}"""
    seen=set()
    found={}
    pending=[start]
    for _ in range(8):
        if not pending:break
        ids=pending[:5]
        seen.update(ids)
        try:
            r=requests.post('https://graphql.anilist.co',json=dict(query=query,variables={'ids':ids}),timeout=6)
            r.raise_for_status()
            data=r.json()['data']['Page']['media']
        except Exception:
            if len(found)>1:break
            raise ValueError('Could not load seasons. Press s to retry.')
        for m in data:
            found[m['id']]=m
            for edge in m['relations']['edges']:
                n=edge['node']
                if edge['relationType'] not in ('PREQUEL','SEQUEL') or n['type']!='ANIME' or n['isAdult']:continue
                found.setdefault(n['id'],n)
        pending=[i for i in found if i not in seen]
    def date(m):
        return tuple(m['startDate'][part] or 9999 for part in ('year','month','day'))
    return sorted(found.values(),key=date),bool(pending)

def catalog(q='',ids=None):
    arg='id_in:$ids' if ids else 'search:$q' if q else 'sort:TRENDING_DESC'
    params='($ids:[Int])' if ids else '($q:String)' if q else ''
    query='query'+params+'{Page(perPage:50){media(type:ANIME,isAdult:false,'+arg+'){id title{english romaji} episodes coverImage{large}}}}'
    r=requests.post('https://graphql.anilist.co',json=dict(query=query,variables={'ids':ids} if ids else {'q':q} if q else {}),timeout=12)
    r.raise_for_status()
    return r.json()['data']['Page']['media']
def remove_show(show_id, expected):
    import tempfile
    original=hist.read_bytes()
    if history().get(show_id)!=expected:
        return False
    marker=b'al:'+str(show_id).encode()
    kept=[line for line in original.splitlines(True)
          if line.split(b'\t',2)[1:2]!=[marker]]
    with tempfile.NamedTemporaryFile(dir=hist.parent,delete=False) as f:
        temp=Path(f.name)
    try:
        temp.write_bytes(b''.join(kept))
        temp.chmod(hist.stat().st_mode & 0o777)
        if hist.read_bytes()!=original:
            return False
        temp.replace(hist)
        import shutil
        shutil.rmtree(hist.parent/'positions'/str(int(show_id)),ignore_errors=True)
        return True
    finally:
        temp.unlink(missing_ok=True)

def history():
    rows={}
    if hist.exists():
        for line in reversed(hist.read_text(encoding='utf-8').splitlines()):
            parts=line.split('\t')
            if len(parts)==3 and re.fullmatch(r'al:\d+',parts[1]) and re.fullmatch(r'\d+(\.\d+)?',parts[0]):
                rows[int(parts[1][3:])]=(parts[2],parts[0])
    return rows
def resolve(m):
    for title in dict.fromkeys(m['title'].values()):
        if not title:continue
        for row in backend('search',TERM_QUERY=title):
            if row.startswith(str(m['id'])+':'):
                addr,name=row.split('\t')[:2]
                eps=[e for e in backend('eps',ADDR=addr) if re.fullmatch(r'\d+(\.\d+)?',e)]
                if eps:return addr,name,eps
    raise ValueError('No available episodes found for this title.')
import time,base64,threading,queue,io
if WIN:
    import msvcrt,ctypes
else:
    import tty,termios,select
def has_input():
    if not WIN:return select.select([0],[],[],.1)[0]
    for _ in range(5):
        if msvcrt.kbhit():return True
        time.sleep(.02)
    return False
from PIL import Image
kitty='kitty' in os.getenv('TERM','') or bool(os.getenv('KITTY_WINDOW_ID'))
esc='\033['
reset=esc+'0;38;2;255;232;236;48;2;28;12;19m'
rose=esc+'1;38;2;255;89;120m'
dim=esc+'38;2;221;154;172m'
active=esc+'1;38;2;39;5;16;48;2;255;89;120m'
delete='\033_Ga=d,d=I,i=7521,q=2\033\\' if kitty else ''
if kitty:delete+='\033_Ga=d,d=I,i=7522,q=2\033\\'
def art(im,x,y,w,h,image_id=7521):
    if kitty:
        out=io.BytesIO()
        im.save(out,'PNG')
        raw=base64.b64encode(out.getvalue()).decode()
        data=f'{esc}{y};{x}H'
        for i in range(0,len(raw),4096):
            head=f'a=T,f=100,i={image_id},c={w},r={h},C=1,q=2,' if not i else 'q=2,'
            data+='\033_G'+head+'m='+str(int(i+4096<len(raw)))+';'+raw[i:i+4096]+'\033\\'
        return data
    p=im.resize((w,h*2)).load()
    rgb=lambda v:';'.join(map(str,v))
    return ''.join(f'{esc}{y+j};{x}H'+''.join(f'{esc}38;2;{rgb(p[i,j*2])};48;2;{rgb(p[i,j*2+1])}m▀' for i in range(w))+reset for j in range(h))
from functools import lru_cache
corner_rows=(root/'wink.txt').read_text(encoding='utf-8').splitlines()
dots=((1,8),(2,16),(4,32),(64,128))
@lru_cache(maxsize=1)
def dot_map():
    from PIL import ImageFilter
    mask=Image.new('L',(2*max(map(len,corner_rows)),4*len(corner_rows)))
    for j,row in enumerate(corner_rows):
        for i,c in enumerate(row):
            for dy,pair in enumerate(dots):
                for dx,bit in enumerate(pair):
                    if ord(c)&bit:mask.putpixel((2*i+dx,4*j+dy),255)
    mask=mask.crop(mask.getbbox())
    thick=mask.resize((mask.width*4,mask.height*4),Image.Resampling.NEAREST)
    return thick.filter(ImageFilter.MaxFilter(3))
@lru_cache(maxsize=6)
def corner(w,h,y,x):
    mask=dot_map()
    if kitty:
        img=Image.new('RGBA',mask.size,(255,105,136,0))
        img.putalpha(mask)
        return art(img,x,y,w,h,7522)
    p=mask.resize((w*2,h*4),Image.Resampling.LANCZOS).load()
    out=[rose]
    for j in range(h):
        out.append(f'{esc}{y+j};{x}H')
        for i in range(w):
            bits=sum(bit for dy,pair in enumerate(dots) for dx,bit in enumerate(pair)
                     if p[2*i+dx,4*j+dy]>=65)
            out.append(chr(0x2800+bits))
    return ''.join(out)+reset
def title(m):return m['title']['english'] or m['title']['romaji']
def cover(m):
    path=cache/(str(m['id'])+'.jpg')
    if not path.exists():
        if 'coverImage' not in m:m=catalog(ids=[m['id']])[0]
        r=requests.get(m['coverImage']['large'],timeout=10);r.raise_for_status()
        path.write_bytes(r.content)
    try:return Image.open(path).convert('RGB')
    except OSError:path.unlink(missing_ok=True);raise
def write(s):sys.stdout.write(s);sys.stdout.flush()
def key():
    if WIN:
        c=msvcrt.getwch()
        if c in ('\x00','\xe0'):
            return {'H':'k','P':'j','M':'right','K':'left'}.get(msvcrt.getwch(),'')
        return c
    raw=os.read(0,1)
    if not raw:raise KeyboardInterrupt
    while raw[0]>=192 and len(raw)<(2 if raw[0]<224 else 3 if raw[0]<240 else 4):raw+=os.read(0,1)
    c=raw.decode(errors="replace")
    if c=='\033':
        if not select.select([0],[],[],.04)[0]:return c
        c=os.read(0,1).decode(errors='replace')
        if c in '[O':
            c=os.read(0,1).decode(errors='replace')
            while not '@'<=c<='~':c=os.read(0,1).decode(errors='replace')
            return {'A':'k','B':'j','C':'right','D':'left'}.get(c,'')
        return ''
    return c
events=queue.Queue()
def job(kind,fn):
    def run():
        try:events.put((kind,fn(),None))
        except Exception as e:events.put((kind,None,str(e)))
    threading.Thread(target=run,daemon=True).start()
def cell_ratio(W,H):
    if WIN:return 2
    import fcntl,struct
    _,_,px,py=struct.unpack('HHHH',fcntl.ioctl(1,termios.TIOCGWINSZ,bytes(8)))
    ratio=py*W/(px*H) if px and py else 2
    if not 1<=ratio<=4:ratio=2
    return ratio
def main():
    confirm=False;rows={};tab=idx=0;items=[];images={};mode='sub';msg='';detail=None;query='';typing=False;busy=False;serial=0
    parent=None
    tabs=['Continue Watching','Trending','Search']
    def load():
        nonlocal items,idx,msg,serial,rows,detail,parent
        parent=None
        serial+=1;idx=0;items=[];detail=None;rows=history();msg=''
        if tab==0:
            items=[dict(id=k,title=dict(english=t)) for k,(t,e) in rows.items()]
            if not items:msg='No history yet. Press / to search.'
        elif tab==1 or query:
            msg='Loading titles…'
            job(('list',serial),lambda q=query if tab==2 else '':catalog(q))
    def draw():
        W,H=os.get_terminal_size()
        lines=[delete,reset,esc+'2J']
        def put(y,x,s,color='',limit=None):
            s=''.join(c if c.isprintable() else ' ' for c in s)
            n=min(W-x,limit or W)
            if n>0 and 0<y<=H:lines.append(f'{esc}{y};{x}H'+color+(s if len(s)<=n else s[:n-1]+'…')+reset)
        put(2,3,'▶ ANI',rose)
        x=11
        for i,t in enumerate(tabs):
            put(2,x,' '+t+' ',active if tab==i else dim);x+=len(t)+4
        put(4,3,'Seasons & related releases' if parent else '/ '+query+('▏' if typing else '') if tab==2 else tabs[tab]+'   ·   '+str(len(items)),rose)
        h=max(1,min(H-10,22,W//4));w=int(h*1.4) if W>=60 and H>=16 else 0
        cover_x=3;left=w+6 if w else 3
        if not parent and tab==0 and not detail and W>=46 and H>=20:
            ratio=cell_ratio(W,H)*dot_map().width/dot_map().height
            ch=max(2,min(14,int(max(14,W-36)/ratio),round((H-8)*0.4)+max(1,round((H-8)*0.06))))
            cw=round(ratio*ch)
            if items and w:
                h=min(h,H-8-ch)
                w=int(h*1.4)
                ch=min(H-8-h,max(1,round(w/ratio)))
                cw=min(w,round(ch*ratio))
            left=max(cw,w)+6
            cover_x=3+max(0,cw-w)//2
            lines.append(corner(cw,ch,6+h if items and w else H-2-ch,3+max(0,w-cw)//2))
        if items:
            m=items[idx];k=m['id']
            if w:
                if k not in images:
                    images[k]=None;job(('art',k),lambda m=m:cover(m))
                if images[k]:lines.append(art(images[k],cover_x,6,w,h))
                else:put(6,cover_x,'Cover unavailable' if images[k] is False else 'Loading cover…',dim,w)
            if detail:
                a,t,eps=detail
                put(6,left,title(m),rose)
                put(8,left,'◀   Episode '+eps[num]+'   ▶',active)
                saved=position(k,eps[num])
                if saved:put(9,left,'Resume '+stamp(saved)+'   [0] Play from start',rose)
                put(10,left,'Audio   '+mode.upper()+'    [d] switch')
                put(11,left,'Autoplay on  ·  Quit mpv to stop',dim)
                if k in rows:put(12,left,'Last played   E'+rows[k][1],dim)
            else:
                count=max(1,H-9);start=max(0,min(idx-count//2,len(items)-count))
                for j,v in enumerate(items[start:start+count]):
                    sel=j+start==idx
                    suffix='E'+rows[v['id']][1] if v['id'] in rows else ''
                    saved=position(v['id'],suffix[1:]) if suffix else None
                    if saved:suffix+=' '+stamp(saved)
                    width=max(8,len(suffix)+2)
                    prefix=''
                    if parent:
                        prefix=str(v['startDate']['year'] or 'TBA')+' '+(v['format'] or '').replace('_',' ')+'  '
                    put(6+j,left,(' › ' if sel else '   ')+prefix+title(v),active if sel else '',W-left-width)
                    put(6+j,W-width+1,suffix,dim)
        if confirm:
            put(H-2,3,'Remove from Continue Watching?  '+title(items[idx]),rose)
            put(H-1,3,'This clears episode history and all resume points.',dim)
            put(H,2,'Y Remove   N / Esc Cancel',active)
            write(''.join(lines))
            return
        hint='s Seasons   ·   Episode history' if items else 'Episode history  ·  ani-cli'
        if parent and not detail:
            hint='↑↓ Browse   Enter Episodes   Esc Back   s More seasons'
            if items[idx]['status']=='NOT_YET_RELEASED':hint='Not yet released   ·   Esc Back'
        put(H-2,3,msg or ('Enter to search' if typing else hint),rose)
        put(H,2,'← → Episode   Enter Play   Esc Back   d Audio' if detail else '↑↓ Browse   Enter Episodes   Esc Back   q Quit' if parent else (('x Remove   ' if tab==0 and items else '')+'↑↓ Browse   Enter Episodes   Tab Sections   / Search   q Quit'),dim)
        write(''.join(lines))
    load();size=None;dirty=True;refresh=0
    while True:
        while not events.empty():
            (kind,id_),val,error=events.get();dirty=True
            if kind=='art':images[id_]=val or False
            elif id_==serial:
                busy=False;msg=''
                if error:msg='Unable to load titles. Press r to retry.' if kind=='list' else error
                elif kind=='list':
                    items=val
                    if not items:msg='No titles found.'
                elif kind=='seasons':
                    releases,partial=val
                    current=items[idx]['id']
                    if len(releases)<2:
                        msg='No other linked seasons found.'
                    else:
                        if not parent:parent=(items,idx,detail,num if detail else 0)
                        items=releases;detail=None
                        idx=next((i for i,v in enumerate(items) if v['id']==current),0)
                        if partial:msg='Partial list. Select a season and press s to explore further.'
                elif kind=='episodes':
                    detail=val;eps=val[2];last=rows.get(items[idx]['id'],('',None))[1]
                    num=0
                    if last in eps:
                        advance=position(items[idx]['id'],last) is None
                        num=min(eps.index(last)+int(advance),len(eps)-1)
                elif kind=='play':
                    load();msg='Sent episode to mpv.'
        if time.monotonic()>=refresh and not (busy or typing or confirm or detail):
            refresh=time.monotonic()+2
            if history()!=rows:
                if tab==0 and not parent:
                    selected=items[idx]['id'] if items else None
                    load()
                    idx=next((i for i,m in enumerate(items) if m['id']==selected),0)
                else:rows=history()
                dirty=True
        if dirty or os.get_terminal_size()!=size:
            size=os.get_terminal_size();draw();dirty=False
        if not has_input():continue
        c=key();dirty=True
        if confirm:
            confirm=False
            if c in ('y','Y'):
                k=items[idx]['id']
                pos=idx
                try:
                    removed=remove_show(k,rows[k])
                    load()
                    idx=max(0,min(pos,len(items)-1))
                    msg=('Removed from history.' if removed else 'History changed. Review and try again.')
                except OSError:
                    msg='Could not update history.'
            else:msg='Removal cancelled.'
            continue
        if typing:
            if c=='\033':typing=False;tab=0;load()
            elif c in ('\n','\r') and query.strip():typing=False;load()
            elif c in ('\x7f','\b'):query=query[:-1]
            elif len(c)==1 and c.isprintable():query+=c
            continue
        if c=='q':return
        if busy:
            if c=='\033' and msg.startswith('Finding seasons'):
                serial+=1;busy=False;msg=''
            continue
        if c=='s' and items:
            busy=True;msg='Finding seasons…   Esc Cancel'
            job(('seasons',serial),lambda k=items[idx]['id']:seasons(k))
            continue
        if parent and not detail:
            msg=''
            if c=='\033':
                items,idx,detail,num=parent;parent=None
            elif c in ('j','k','left','right'):
                idx=(idx+(1 if c in ('j','right') else -1))%len(items)
            elif c in ('\r','\n') and items[idx]['status']!='NOT_YET_RELEASED':
                busy=True;msg='Finding episodes…'
                job(('episodes',serial),lambda m=items[idx]:resolve(m))
            continue
        if c=='x' and tab==0 and items and not detail:
            confirm=True
            continue
        if detail:
            a,t,eps=detail
            if c in ('left','k'):num=max(0,num-1)
            elif c in ('right','j'):num=min(len(eps)-1,num+1)
            elif c=='d':mode='dub' if mode=='sub' else 'sub'
            elif c=='\033':detail=None;msg=''
            elif c in ('\r','\n','0'):
                msg='Opening episode '+eps[num]+'…';busy=True
                job(('play',serial),lambda restart=c=='0':backend('play',restart=restart,ADDR=a,NAME_GUI=t,EP_GUI=eps[num],EPS_GUI='\n'.join(eps),ANI_CLI_MODE=mode))
        elif c in ('/','\t','right','left','\033'):
            tab=2 if c=='/' else 0 if c=='\033' else (tab+(-1 if c=='left' else 1))%3
            typing=tab==2;query='';load()
        elif c=='r':load()
        elif items:
            if c in ('j','k'):idx=(idx+(1 if c=='j' else -1))%len(items)
            elif c in ('\r','\n'):
                busy=True;msg='Finding episodes…'
                job(('episodes',serial),lambda:resolve(items[idx]))
def autoplay():
    env=os.environ
    ep=env['EP_GUI']
    episodes=env['EPS_GUI'].splitlines()
    i=episodes.index(ep)+1
    if i>=len(episodes):return
    show=int(env['ADDR'].split(':')[0])
    if history().get(show,('',None))[1]!=ep:return
    env['ANI_CLI_PLAYER_FLAGS']=env.get('ANI_BASE_FLAGS','')
    attrs={k:env[k] for k in ('ADDR','NAME_GUI','EPS_GUI','ANI_CLI_MODE')}
    try:
        backend('play',EP_GUI=episodes[i],**attrs)
    except Exception:
        import shutil
        if shutil.which('notify-send'):
            subprocess.run(['notify-send','Ani','Could not start the next episode. Reopen it in ani.'])

if __name__=='__main__':
    if sys.argv[1:]==['--autoplay']:
        autoplay()
        sys.exit(0)
    if not (os.isatty(0) and os.isatty(1)):
        sys.exit("Open a terminal and run ani.")
    if WIN:
        sys.stdout.reconfigure(encoding='utf-8')
        kernel=ctypes.windll.kernel32
        handle=ctypes.c_void_p(msvcrt.get_osfhandle(1))
        old=ctypes.c_uint()
        if not kernel.GetConsoleMode(handle,ctypes.byref(old)) or not kernel.SetConsoleMode(handle,old.value|4):
            sys.exit('Please use Windows Terminal.')
    else:
        old=termios.tcgetattr(0)
        tty.setcbreak(0)
    try:
        write(esc+'?1049h'+esc+'?25l');main()
    except KeyboardInterrupt:pass
    finally:
        write(delete+esc+'0m'+esc+'?25h'+esc+'?1049l')
        if WIN:kernel.SetConsoleMode(handle,old.value)
        else:termios.tcsetattr(0,termios.TCSADRAIN,old)
