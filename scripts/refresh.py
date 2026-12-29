"""Refresh the profile from public GitHub data. No third-party runtime packages."""
import os, json, urllib.request, time, datetime as dt, calendar, collections
from pathlib import Path
from xml.sax.saxutils import escape
import base64, hashlib, math
COLORS={'Cyan':'#48e3ff','Blue':'#8bb1ff','Mint':'#64e8bc','Amber':'#ffbd60','Violet':'#cb9aff','Rose':'#ff9fb5'}
BG='#081223'
INK='#ecf5ff'
def text(x,y,t,size=24,c=INK,anchor='start',weight=500):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="Arial,sans-serif" font-size="{size}" font-weight="{weight}" fill="{c}">{escape(str(t))}</text>'
def rect(x,y,w,h,c,r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>'
def svg(title,w,h,s):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><title>{escape(title)}</title><style>@media(prefers-reduced-motion:no-preference){{.pulse{{animation:p 3s ease-in-out infinite alternate}}@keyframes p{{to{{opacity:.45}}}}}}</style>'+rect(0,0,w,h,BG,19)+s+'</svg>'


OUT=Path(__file__).resolve().parents[1]/'assets'
DAY=dt.timedelta(days=1)
def api(url,body=None):
    req=urllib.request.Request('https://api.github.com/'+url,data=json.dumps(body).encode() if body else None,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Content-Type':'application/json','User-Agent':'mh-miyad-profile'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req,timeout=40) as response:
                data=json.load(response)
            if isinstance(data,dict) and data.get('errors'):
                raise RuntimeError([e['message'][:220] for e in data['errors']])
            return data
        except (urllib.error.URLError,TimeoutError,RuntimeError):
            if attempt==2:raise
            time.sleep(3*(attempt+1))
def query(q,**vars):
    return api('graphql',{'query':q,'variables':vars})['data']['user']
def history():
    now=dt.datetime.now(dt.timezone.utc)
    profile=query('{user(login:"mh-miyad"){id createdAt}}')
    joined=dt.date.fromisoformat(profile['createdAt'][:10])
    counts={}
    for year in range(joined.year,now.year+1):
        start=f'{year}-01-01T00:00:00Z'
        end=f'{year}-12-31T23:59:59Z' if year<now.year else now.strftime('%Y-%m-%dT%H:%M:%SZ')
        u=query('''query($start:DateTime!,$end:DateTime!){user(login:"mh-miyad"){
        contributionsCollection(from:$start,to:$end){contributionCalendar{weeks{contributionDays{date contributionCount}}}}
        }}''',start=start,end=end)
        for week in u['contributionsCollection']['contributionCalendar']['weeks']:
            for day in week['contributionDays']:
                d=dt.date.fromisoformat(day['date'])
                if joined<=d<=now.date() and d.year==year:counts[d]=day['contributionCount']
    if len(counts)!=(now.date()-joined).days+1:raise ValueError('Incomplete account history')
    return profile['id'],counts
def repositories(author):
    stars=0
    languages=collections.Counter()
    cursor=None
    while True:
        page=query('''query($cursor:String,$author:ID!){user(login:"mh-miyad"){
          repositories(first:15,after:$cursor,ownerAffiliations:[OWNER],privacy:PUBLIC,isFork:false){
            pageInfo{hasNextPage endCursor}
            nodes{stargazerCount primaryLanguage{name} defaultBranchRef{target{... on Commit{
              history(first:1,author:{id:$author}){totalCount}
            }}}}
          }
        }}''',cursor=cursor,author=author)['repositories']
        for repo in page['nodes']:
            stars+=repo['stargazerCount']
            if not repo['defaultBranchRef']:continue
            count=repo['defaultBranchRef']['target']['history']['totalCount']
            if count:languages[(repo['primaryLanguage'] or {'name':'Unclassified'})['name']]+=count
        if not page['pageInfo']['hasNextPage']:return stars,languages
        cursor=page['pageInfo']['endCursor']
def visitors():
    people={}
    page=1
    options={'Add my signal - '+c:c for c in COLORS}
    options.update({'Weave my tile - '+c:k for c,k in zip(['Red','Blue','Green','Gold','Purple','Ivory'],['Rose','Blue','Mint','Amber','Violet','Cyan'])})
    options['Add my star']='Blue'
    while True:
        items=api(f'repos/mh-miyad/mh-miyad/issues?state=open&sort=created&direction=desc&per_page=100&page={page}')
        for issue in items:
            user=issue.get('user') or {}
            if 'pull_request' not in issue and user.get('type')=='User' and issue['title'] in options:
                people.setdefault(user['login'],options[issue['title']])
        if len(items)<100:return list(reversed(list(people.items())))
        page+=1
def streaks(counts):
    best=run=0
    last=None
    for d,n in sorted(counts.items()):
        run=(run+1 if last==d-DAY else 1) if n else 0
        best=max(best,run)
        if n:last=d
    d=max(counts)
    if not counts[d]:d-=DAY
    current=0
    while counts.get(d,0):
        current+=1
        d-=DAY
    return current,best
def summary(counts,stars):
    end=max(counts)
    start=end-364*DAY
    recent={d:v for d,v in counts.items() if d>=start}
    current,best=streaks(counts)
    peak=max(recent,key=recent.get)
    return f'''| GitHub statistics | Result |
|:--|--:|
| Total contributions since {min(counts):%b %Y} | **{sum(counts.values()):,}** |
| Current streak | **{current:,} days** |
| Longest streak | **{best:,} days** |
| Stars earned | **{stars:,}** |
| Contributions in 365 days | **{sum(recent.values()):,}** |
| Active days in 365 days | **{sum(n>0 for n in recent.values())}** |
| Best day in 365 days · {peak:%d %b %Y} | **{recent[peak]:,}** |

Updated {end:%d %b %Y} UTC · [Public repositories](https://github.com/mh-miyad?tab=repositories)'''
def activity(counts):
    end=max(counts)
    start=end-364*DAY
    first=start-DAY*((start.weekday()+1)%7)
    palette=['#182943','#244993','#416eed','#24ace9','#5ff5db']
    b=text(34,51,'Contribution calendar',32,INK,'start',700)
    b+=text(836,48,'Less',23)
    for k,c in enumerate(palette):b+=rect(902+25*k,29,19,19,c,4)
    b+=text(1041,48,'More',23)
    last=-4
    for i in range(371):
        d=first+i*DAY
        if d<start or d>end:continue
        x=35+(i//7)*20
        y=84+(i%7)*20
        n=counts.get(d,0)
        c=palette[sum(n>=k for k in (1,6,15,30))]
        b+=f'<g><title>{d} · {n} contributions</title>'+rect(x,y,17,17,c,4)+'</g>'
        if d.day==1 and i//7<51 and i//7-last>=3:
            b+=text(x,256,calendar.month_abbr[d.month],22,'#b9cbe3')
            last=i//7
    return svg('Daily contribution calendar',1130,284,b)
def week(counts):
    days=[max(counts)-i*DAY for i in range(7,0,-1)]
    peak=max(1,max(counts.get(d,0) for d in days))
    b=text(35,49,'Last seven complete days',30,INK,'start',600)
    b+=text(1086,49,str(sum(counts.get(d,0) for d in days))+' contributions',28,'#6ae5dc','end',600)
    for i,d in enumerate(days):
        n=counts.get(d,0)
        x=103+i*153
        bar=round(99*n/peak)
        b+=rect(x-49,207-bar,98,max(bar,2),'#42e4d5' if n==peak else '#5186f6',6)
        b+=text(x,194-bar,n,25,INK,'middle',600)+text(x,248,d.strftime('%b %d'),24,'#c2d5e7','middle')
    return svg('Contributions over the last seven full days',1130,279,b)
def chart(langs,mobile=False):
    total=sum(langs.values())
    rows=[(k,v) for k,v in langs.most_common() if k!='Unclassified'][:7]
    w=600 if mobile else 1130
    pitch=78 if mobile else 56
    b=''
    for i,(name,n) in enumerate(rows):
        y=44+i*pitch
        width=538 if mobile else 590
        b+=text(32 if mobile else 221,y,name,24,INK,'start' if mobile else 'end',600)
        b+=text(w-32,y,f'{n:,}  ({n/total:.1%})',24,'#d6e6ff','end')
        left=31 if mobile else 249
        top=y+13 if mobile else y-20
        b+=rect(left,top,width,16,'#1b2b47',8)+rect(left,top,max(6,round(width*n/rows[0][1])),16,['#4ee5d5','#46bcff','#618bff','#9385ff','#b493ff','#c2bcff','#8dd6ef'][i],8)
    return svg('Commits by repository language',w,44+len(rows)*pitch,b)
def signals(people):
    h=160+((max(1,len(people))-1)//5)*129
    b=''
    if not people:
        b=text(37,66,'Visitor signals',36,INK,'start',700)+text(38,112,'Be the first to sign.',26,'#a9bfe0')
        for i in range(76):
            v=5+round(46*abs(math.sin(i*.21))**3*(i%8+4)/12)
            b+=f'<g class="pulse" style="animation-delay:-{i/12}s">'+rect(431+i*8,80-v,4,2*v,'#5af4e1' if i<38 else '#8785ff',2)+'</g>'
    for i,(name,c) in enumerate(people):
        x=35+(i%5)*214
        y=70+129*(i//5)
        for j,value in enumerate(hashlib.sha256(name.lower().encode()).digest()):
            v=3+value%34
            b+=rect(x+j*6,y-v,4,2*v,COLORS[c],2)
        b+=text(x+95,y+72,name if len(name)<17 else name[:14]+'…',20,INK,'middle')
    return svg('Guestbook signatures',1060,h,b)
def official_logo():
    # Pin a local copy of the public Royex header mark on a dark surface.
    target=OUT/'royex.svg'
    if target.exists():return
    try:
        with urllib.request.urlopen(urllib.request.Request('https://www.royex.ae/images/logo.png',headers={'User-Agent':'Miyad-Profile/1.0'}),timeout=12) as response:
            raw=response.read(100000)
        if not raw.startswith(b'\x89PNG\r\n\x1a\n') or len(raw)>=100000:raise ValueError('Unexpected logo format')
        data=base64.b64encode(raw).decode('ascii')
        target.write_text('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 174 72" width="174" height="72"><rect width="174" height="72" rx="10" fill="#111"/><image x="12" y="12" width="150" height="48" xlink:href="data:image/png;base64,'+data+'"/></svg>')
    except (OSError,ValueError):
        print('Royex header image unavailable')
if __name__=='__main__':
    author,counts=history()
    stars,languages=repositories(author)
    people=visitors()
    graphics={'calendar':activity(counts),'week':week(counts),'languages-v2':chart(languages),'languages-v2-mobile':chart(languages,True),'signals':signals(people)}
    for name,data in graphics.items():
        (OUT/(name+'.svg')).write_text(data+'\n',encoding='utf-8')
    report=summary(counts,stars)
    readme=OUT.parent/'README.md'
    body=readme.read_text(encoding='utf-8')
    start='<!-- github-stats:start -->'
    end='<!-- github-stats:end -->'
    if body.count(start)==body.count(end)==1:
        before,block=body.split(start)
        after=block.split(end,1)[1]
        readme.write_text(before+start+'\n\n'+report+'\n\n'+end+after,encoding='utf-8')
    else:
        print(report)
    official_logo()
