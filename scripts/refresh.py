"""Refresh the profile from public GitHub data. No third-party runtime packages."""
import random, os, json, urllib.request, time, datetime as dt, calendar, collections
from pathlib import Path
from weave import NAVY, CREAM, GOLD, TEAL, RED, BLUE, COLORS, rect, text, hem, motif, doc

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
def history(now):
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
def activity_periods(now,counts):
    today=now.date()
    yesterday=today-DAY
    year=today.year-1
    periods=[
        ('Today',today,today),
        ('Yesterday',yesterday,yesterday),
        ('Last 365 days',today-364*DAY,today),
        (str(year),dt.date(year,1,1),dt.date(year,12,31))]
    rows=[]
    for label,start,end in periods:
        start_time=f'{start}T00:00:00Z'
        end_time=now.strftime('%Y-%m-%dT%H:%M:%SZ') if end==today else f'{end}T23:59:59Z'
        result=query('''query($start:DateTime!,$end:DateTime!){user(login:"mh-miyad"){
            contributionsCollection(from:$start,to:$end){totalCommitContributions}
        }}''',start=start_time,end=end_time)
        commits=result['contributionsCollection']['totalCommitContributions']
        contributions=sum(n for d,n in counts.items() if start<=d<=end)
        rows.append((label,commits,contributions))
    return rows

def period_table(now,rows):
    lines=['| Period | Commits | Contributions |','|:--|--:|--:|']
    for label,commits,contributions in rows:
        lines.append(f'| {label} | **{commits:,}** | **{contributions:,}** |')
    lines.extend(['',f'GitHub snapshot · {now:%d %b %Y at %H:%M} UTC · Updated daily'])
    return '\n'.join(lines)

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
    options={'Weave my tile - '+c:c for c in COLORS}
    options['Add my star']='Blue'
    # Keep existing guestbook entries from the waveform version.
    options.update({'Add my signal - '+k:v for k,v in zip(
        ['Rose','Blue','Mint','Amber','Violet','Cyan'],['Red','Blue','Green','Gold','Purple','Ivory'])})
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
def previous_streak(counts):
    # Skip an active run (including the grace period for an unfinished day).
    current,_=streaks(counts)
    d=max(counts)
    if not counts[d]:d-=DAY
    d-=current*DAY
    while d in counts and not counts[d]:d-=DAY
    length=0
    while counts.get(d,0):
        length+=1
        d-=DAY
    return length

def duration(n):
    return f'{n:,} day' if n==1 else f'{n:,} days'

def summary(counts,stars):
    end=max(counts)
    start=end-364*DAY
    recent={d:v for d,v in counts.items() if d>=start}
    current,best=streaks(counts)
    peak=max(recent,key=recent.get)
    return f'''| GitHub statistics | Result |
|:--|--:|
| Total contributions since {min(counts):%b %Y} | **{sum(counts.values()):,}** |
| Current streak | **{duration(current)}** |
| Previous streak | **{duration(previous_streak(counts))}** |
| Longest streak | **{best:,} days** |
| Stars earned | **{stars:,}** |
| Contributions in 365 days | **{sum(recent.values()):,}** |
| Active days in 365 days | **{sum(n>0 for n in recent.values())}** |
| Best day in 365 days · {peak:%d %b %Y} | **{recent[peak]:,}** |

Updated {end:%d %b %Y} UTC · [Public repositories](https://github.com/mh-miyad?tab=repositories)'''
def week(counts):
    days=[max(counts)-i*DAY for i in range(7,0,-1)]
    peak=max(1,max(counts.get(d,0) for d in days))
    b=text(52,54,'Last seven complete days',30,CREAM,'start',600)
    b+=text(1070,54,str(sum(counts.get(d,0) for d in days))+' contributions',28,GOLD,'end',600)
    for i,d in enumerate(days):
        n=counts.get(d,0)
        x=103+i*153
        bar=round(99*n/peak)
        b+=rect(x-49,207-bar,98,max(bar,2),GOLD if n==peak else TEAL)
        b+=text(x,194-bar,n,25,CREAM,'middle',600)+text(x,248,d.strftime('%b %d'),24,'#c2d5e7','middle')
    return doc('Contributions over the last seven full days',1130,279,hem(1130,279,rect(30,12,1070,255,NAVY)+b,11))
def activity(counts,stars,mobile=False):
    today=max(counts)
    start=today-364*DAY
    first=start-DAY*((start.weekday()+1)%7)
    recent=sum(n for d,n in counts.items() if start<=d<=today)
    b=rect(0,0,1200,458,'#0f1e38')
    b+=text(35,46,f'{recent:,} contributions in the last 365 days',32,CREAM,'start',700)
    scale=['#263c66','#5469a6','#7c9dd7','#b9d4ef',CREAM]
    b+=text(895,43,'Less',21)
    for i,c in enumerate(scale):b+=rect(957+25*i,25,19,19,c)
    b+=text(1098,43,'More',21)
    b+=f'<g transform="translate(0 68)">'+hem(1200,202,rect(30,10,1140,182,NAVY),13)+'</g>'
    for i in range(371):
        d=first+i*DAY
        if not start<=d<=today:continue
        x=57+20.55*(i//7)
        n=counts.get(d,0)
        y=97+21*(i%7)
        level=sum(n>=k for k in (1,6,15,30))
        b+=f'<g><title>{d} · {n} contributions</title>'+rect(round(x,2),y,18.6,18.6,scale[level])+'</g>'
        if d.day==1 and i//7<51:b+=text(round(x,1),302,calendar.month_abbr[d.month],22,'#b6c7e4')
    b+='<g class="shuttle">'+rect(0,251,87,4,GOLD)+rect(87,251,19,4,CREAM)+'</g>'
    current,best=streaks(counts)
    if mobile:
        b=rect(0,0,600,442,'#0f1e38')+text(15,36,f'{recent:,} contributions in the last 365 days',26,CREAM,'start',700)+'<g transform="translate(0 18) scale(.5)">'+b[b.index('<g transform="translate(0 68)'):].replace('font-size="22"','font-size="29"')+'</g>'
    for k,(n,label,sub) in enumerate([(sum(counts.values()),'Total contributions',f'Since {min(counts):%b %Y}'),(current,'Current streak','Days in a row'),(best,'Longest streak','Days in a row'),(stars,'Stars earned','Public originals')]):
        x=40+296*k
        if mobile:
            x=24+293*(k%2)
            y=228+123*(k//2)
            b+=text(x,y,f'{n:,}',43,CREAM,'start',700)+text(x,y+31,label,24,GOLD,'start',600)+text(x,y+57,sub,20,'#c7d4e5')
            continue
        b+=text(x,370,f'{n:,}',52,CREAM,'start',700)+text(x,407,label,27,GOLD,'start',600)+text(x,437,sub,22,'#c7d4e5')
    return doc('Contribution calendar and lifetime statistics',600 if mobile else 1200,442 if mobile else 458,b)
def today_tile(counts):
    d=max(counts)-DAY
    n=counts.get(d,0)
    b=rect(0,0,1200,314,'#0f1e38')
    b+=hem(320,314,rect(30,6,260,302,NAVY)+motif(160,157,11,d,n,GOLD,11),13)
    b+=text(350,49,d.strftime('%A, %B %d'),38,CREAM,'start',700)+text(350,91,f'{n} contributions',27,TEAL)
    for i,c in enumerate(COLORS.values()):
        day=d-(6-i)*DAY
        amount=counts.get(day,0)
        x=351+i*140
        b+=rect(x,117,130,122,NAVY)+motif(x+65,178,7,day,amount,c,8)
        b+=text(x+65,268,day.strftime('%b %d'),24,CREAM,'middle',600)+text(x+65,297,amount,22,GOLD,'middle')
    return doc('Last complete UTC day and six preceding days',1200,314,b)
def chart(langs,mobile=False):
    total=sum(langs.values())
    rows=[(k,v) for k,v in langs.most_common() if k!='Unclassified'][:7]
    h=44+len(rows)*50
    b=rect(0,0,1200,h,'#0f1e38')
    if not rows:return doc('Languages',1200,80,rect(0,0,1200,80,NAVY)+text(30,50,'No matching public commits yet.'))
    if mobile:
        h=30+len(rows)*76
        b=rect(0,0,600,h,'#0f1e38')
        for i,(name,n) in enumerate(rows):
            y=39+i*76
            b+=text(24,y,name,25,CREAM,'start',600)+text(572,y,f'{n:,}  ({n/total:.1%})',24,CREAM,'end')
            width=max(3,round(540*n/rows[0][1]))
            b+=rect(24,y+13,550,18,NAVY)+rect(24,y+13,width,18,RED)+rect(24+width,y+13,5,18,GOLD)
        return doc('Top languages',600,h,b)
    for i,(name,n) in enumerate(rows):
        y=22+i*50
        b+=text(246,y+25,name,24 if len(name)<16 else 18,CREAM,'end',600)
        width=max(3,round(615*n/rows[0][1]))
        b+=rect(266,y,633,32,NAVY)+rect(266,y,width,32,RED)+rect(266+width,y,5,32,GOLD)+rect(274+width,y,4,32,TEAL)
        b+=text(930,y+25,f'{n:,}   ({n/total:.1%})',25)
    return doc('Public default branch commits by repository language',1200,h,b)
def rug(people,counts):
    rows=max(1,(len(people)+8)//8)
    height=56+151*rows
    b=rect(30,0,1140,height,NAVY)
    for i in range(rows*8):
        x,y=40+i%8*140,28+i//8*151
        if i<len(people):
            user,color=people[i]
            b+=rect(x,y,136,147,'#101d37')+motif(x+68,y+59,7,user,24,COLORS[color],7)
            b+=text(x+68,y+135,user if len(user)<=13 else user[:11]+'…',17,CREAM,'middle')
        elif i==len(people):
            b+=rect(x,y,136,147,'#101d37')+text(x+68,y+68,'Your tile',24,CREAM,'middle',700)+text(x+68,y+99,'goes here',21,GOLD,'middle')
        else:
            b+=''.join(rect(x,y+6+k*6,138,1.6,'#516585') for k in range(23))
    current,longest=streaks(counts)
    demo=random.randint(20,100)
    header=rect(0,0,1200,66,'#0f1e38')
    header+=text(32,44,f'{len(people)} signed '+('tile' if len(people)==1 else 'tiles'),30,CREAM,'start',600)
    header+=text(1168,44,f'Demo visitors · {demo}',30,GOLD,'end',600)
    strip=rect(0,0,1200,136,'#0f1e38')
    for i,(label,n) in enumerate([('Current streak',current),('Previous streak',previous_streak(counts)),('Longest streak',longest)]):
        x=200+400*i
        if i:strip+=rect(i*400,25,2,86,'#35496b')
        strip+=text(x,57,duration(n),43,CREAM,'middle',700)+text(x,104,label,29,GOLD,'middle',600)
    body=header+f'<g transform="translate(0 66)">{hem(1200,height,b,15)}</g>'
    body+=f'<g transform="translate(0 {height+66})">{strip}</g>'
    return doc('Signed tiles, simulated visitors and contribution streaks',1200,height+202,body)

def replace_section(body,key,report):
    start=f'<!-- {key}:start -->'
    end=f'<!-- {key}:end -->'
    if body.count(start)!=1 or body.count(end)!=1:
        raise ValueError('Expected a single marker pair for '+key)
    before,block=body.split(start)
    after=block.split(end,1)[1]
    return before+start+'\n\n'+report+'\n\n'+end+after

if __name__=='__main__':
    now=dt.datetime.now(dt.timezone.utc)
    author,counts=history(now)
    periods=activity_periods(now,counts)
    stars,languages=repositories(author)
    people=visitors()
    files={'week':week(counts),'activity-mobile':activity(counts,stars,True),'languages-mobile':chart(languages,True),'activity':activity(counts,stars),'daily':today_tile(counts),'languages':chart(languages),'rug':rug(people,counts)}
    for name,data in files.items():
        (OUT/(name+'.svg')).write_text(data+'\n',encoding='utf-8')
    report=summary(counts,stars)
    readme=OUT.parent/'README.md'
    body=readme.read_text(encoding='utf-8')
    body=replace_section(body,'github-stats',report)
    body=replace_section(body,'rug-activity',period_table(now,periods))
    readme.write_text(body,encoding='utf-8')
