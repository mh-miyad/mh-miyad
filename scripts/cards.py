"""Responsive highlight cards for the profile. All metrics come from refresh.py."""
from pathlib import Path
from xml.sax.saxutils import escape
import json
from weave import doc, text, rect, CREAM, GOLD

ICONS = json.loads(Path(__file__).with_name('card-icons.json').read_text())
# Individual jewel tones echo the woven panels on the profile.
PALETTES = [
    ('#a02442','#61182f','#ffb9a1'), ('#394ba2','#1c2b6d','#b3d9ff'),
    ('#067764','#084940','#90f9dc'), ('#8240a0','#452365','#f8c4ff'),
    ('#984316','#60200e','#ffe69b'), ('#0d6586','#0e355e','#87ecff'),
    ('#7543ad','#3d287b','#e3ccff'), ('#ac2c55','#661f40','#ffc9d2')]
def icon(name,x,y,size,c=CREAM):
    return f'<g transform="translate({x} {y}) scale({size/24:.4f})" color="{c}">{ICONS[name]}</g>'

def frame(i,w,h):
    start,end,accent=PALETTES[i]
    body=f'<defs><linearGradient id="card{i}" x1="0" y1="0" x2=".75" y2="1"><stop stop-color="{start}"/><stop offset="1" stop-color="{end}"/></linearGradient></defs>'
    body+=f'<rect width="{w}" height="{h}" rx="17" fill="url(#card{i})"/><rect width="{w}" height="{h}" rx="17" fill="url(#warp)"/>'
    # Stepped woven corner, kept clear of the text.
    for k in range(6):
        for j in range(6-k):
            if (k+j)%3!=1:
                c=accent if (k+j)%3==0 else GOLD
                body+=rect(w-19-j*10,10+k*10,8,8,c)
    return body

def panel(name,rows,draw,mobile):
    cols=2 if mobile else 4
    gap=16
    w=326
    h=258 if name=='Commits and contributions' else 206
    body=''
    for i,row in enumerate(rows):
        x=(i%cols)*(w+gap)
        y=(i//cols)*(h+gap)
        body+=f'<g transform="translate({x} {y})">'+frame(i,w,h)+draw(i,row)+'</g>'
    return doc(name,cols*(w+gap)-gap,((len(rows)+cols-1)//cols)*(h+gap)-gap,body)

def period(i,row):
    label,commits,contributions=row
    tone=PALETTES[i][2]
    b=icon(['Sun','Moon','CalendarRange','Calendar'][i],21,21,31,tone)
    b+=text(64,47,label,28,CREAM,'start',700)
    b+=text(22,124,f'{contributions:,}',65,'#ffffff','start',700)
    b+=text(24,161,'Contributions',26,tone,'start',600)
    b+=f'<path d="M24 184H302" stroke="{tone}" opacity=".5"/>'
    b+=icon('GitCommitHorizontal',23,205,31,tone)
    b+=text(63,230,'Commits',26,CREAM,'start',600)
    b+=text(303,232,f'{commits:,}',34,'#ffffff','end',700)
    return b

def stat(i,row):
    name,label,value,sub=row
    tone=PALETTES[i][2]
    b=icon(name,22,17,33,tone)
    b+=text(21,88,label,27,CREAM,'start',600)
    b+=text(19,150,f'{value:,}',58,'#ffffff','start',700)
    return b+text(22,185,sub,23,tone,'start',600)

def render(stats,periods):
    files={}
    for mobile in [True,False]:
        suffix='-mobile' if mobile else ''
        files['highlights'+suffix]=panel('GitHub statistics',stats,stat,mobile)
        files['periods'+suffix]=panel('Commits and contributions',periods,period,mobile)
    return files

def picture(key,description,stamp):
    base='https://raw.githubusercontent.com/mh-miyad/mh-miyad/main/assets/'
    return f'''<picture>
  <source media="(max-width: 700px)" srcset="{base}{key}-mobile.svg">
  <img src="assets/{key}.svg" width="100%" alt="{escape(description)}">
</picture>

{stamp}'''
