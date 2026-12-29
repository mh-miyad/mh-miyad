"""Render a contribution calendar and an opt-in guestbook. Python standard library only."""
from pathlib import Path
import os, json, urllib.request, random, datetime, hashlib
from xml.sax.saxutils import escape
ASSETS = Path(__file__).resolve().parents[1] / "assets"
STYLE = '''<style>text{font-family:Arial,sans-serif;fill:#eff6ff}.small{font-size:19px;fill:#a5bedc}
@media(prefers-reduced-motion:no-preference){
.comet{animation:sweep 12s linear infinite}
@keyframes sweep{0%{transform:translateX(-100px)}65%,100%{transform:translateX(1200px)}}
.star{animation:pulse 3s ease-in-out infinite alternate}
@keyframes pulse{to{opacity:.35}}}</style>'''
def svg(title,h,body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="{h}" viewBox="0 0 1080 {h}"><title>{escape(title)}</title>{STYLE}<rect width="1080" height="{h}" fill="#060f1e" rx="16"/>{body}</svg>'
def label(x,y,t,size=21):
    return f'<text x="{x}" y="{y}" font-size="{size}">{escape(str(t))}</text>'
def calendar(data=None):
    if not data:
        return svg('GitHub activity',120,label(36,53,'View my contribution history on GitHub',31)+label(36,91,'The calendar will appear after the first workflow run.'))
    weeks=data['weeks']
    active=sum(d['contributionCount']>0 for w in weeks for d in w['contributionDays'])
    peak=max(d['contributionCount'] for w in weeks for d in w['contributionDays'])
    parts=[]
    for i,(n,caption) in enumerate([(data['totalContributions'],'Contributions'),(active,'Active days'),(peak,'Best day')]):
        x=38+i*350
        parts.append(label(x,55,f'{n:,}',40)+f'<text x="{x}" y="84" class="small">{caption}</text>')
    colors=dict(zip(['NONE','FIRST_QUARTILE','SECOND_QUARTILE','THIRD_QUARTILE','FOURTH_QUARTILE'],['#17273e','#164781','#176ed0','#3d9bff','#91e1ff']))
    last=-5
    for j,w in enumerate(weeks):
        x=38+j*1000/len(weeks)
        for d in w['contributionDays']:
            day=datetime.date.fromisoformat(d['date'])
            if day.day==1 and j-last>=3 and j<len(weeks)-2:
                parts.append(f'<text x="{x}" y="131" class="small">{day:%b}</text>')
                last=j
            parts.append(f'<rect x="{x}" y="{148+19*d["weekday"]}" width="15" height="15" rx="3" fill="{colors[d["contributionLevel"]]}"><title>{day} · {int(d["contributionCount"])} contributions</title></rect>')
    start,end=weeks[0]['contributionDays'][0]['date'],weeks[-1]['contributionDays'][-1]['date']
    parts.append(label(38,321,f'{start}  —  {end}',19))
    parts.append('<g class="comet"><path d="M0 105H80" stroke="#238bff" stroke-width="2"/><circle cx="80" cy="105" r="4" fill="#bbfaff"/></g>')
    return svg('GitHub contributions',346,''.join(parts))
def sky(names):
    rng=random.Random(37)
    out=[f'<circle cx="{rng.randrange(1080)}" cy="{rng.randrange(214)}" r="{rng.random()*1.4:.2f}" fill="#6d92bc" opacity=".55"/>' for _ in range(315)]
    out+=['<path d="M464 215 Q650 -35 1090 67 M560 227 Q840 6 1090 120" fill="none" stroke="#183962" stroke-width="2"/>']
    out.append(label(38,96,'Visitor constellation',36))
    out.append(label(38,142,('Waiting for the first refresh' if names is None else f'{len(names)} visitor'+('' if len(names)==1 else 's')),24))
    points=[]
    for name in sorted(names or []):
        seed=int(hashlib.sha256(name.lower().encode()).hexdigest()[:16],16)
        x,y=450+seed%592,28+(seed//592)%158
        if points and len(points)<60:
            u,v=min(points,key=lambda p:(p[0]-x)**2+(p[1]-y)**2)
            out.append(f'<path d="M{x} {y}L{u} {v}" stroke="#32669c"/>')
        points.append((x,y))
    for i,(x,y) in enumerate(points):
        out.append(f'<g class="star" style="animation-delay:-{i%7*.4}s"><circle cx="{x}" cy="{y}" r="10" fill="#0677fb" opacity=".26"/><circle cx="{x}" cy="{y}" r="4" fill="#aff6ff"/></g>')
    return svg('Visitor constellation',214,''.join(out))
def request(url,body=None):
    req=urllib.request.Request('https://api.github.com/'+url,data=json.dumps(body).encode() if body else None,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Content-Type':'application/json','User-Agent':'mh-miyad-profile'})
    with urllib.request.urlopen(req,timeout=25) as response:
        return json.load(response)
def fetch():
    query='''query { user(login:"mh-miyad") { contributionsCollection { contributionCalendar { totalContributions weeks { contributionDays { date weekday contributionCount contributionLevel } } } } } }'''
    data=request('graphql',{'query':query})
    if data.get('errors'):
        raise RuntimeError('Contribution query failed. Previous graphics preserved.')
    cal=data['data']['user']['contributionsCollection']['contributionCalendar']
    visitors=set()
    page=1
    while True:
        issues=request(f'repos/mh-miyad/mh-miyad/issues?state=open&per_page=100&page={page}')
        for issue in issues:
            author=issue.get('user') or {}
            if 'pull_request' not in issue and issue['title']=='Add my star' and author.get('type')=='User':
                visitors.add(author['login'])
        if len(issues)<100:
            return cal,visitors
        page+=1
if __name__=='__main__':
    cal,names=fetch()
    images={'activity.svg':calendar(cal),'sky.svg':sky(names)}
    for path,body in images.items():
        (ASSETS/path).write_text(body+'\n',encoding='utf-8')
