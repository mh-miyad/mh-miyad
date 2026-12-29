"""Small SVG components shared by the calendar, daily motifs and visitor rug."""
from xml.sax.saxutils import escape
from hashlib import sha256
NAVY,CREAM,GOLD,RED,TEAL,BLUE='#172950','#fff2d4','#f7ba54','#cf424b','#43c6b3','#7098fa'
COLORS={'Red':RED,'Blue':BLUE,'Green':TEAL,'Gold':GOLD,'Purple':'#ba8be2','Ivory':CREAM}
def rect(x,y,w,h,c):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>'
def text(x,y,t,size=24,c=CREAM,anchor='start',weight=500):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="Arial,sans-serif" font-size="{size}" font-weight="{weight}" fill="{c}">{escape(str(t))}</text>'
def doc(title,w,h,b):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><title>{escape(title)}</title>
<style>@media(prefers-reduced-motion:no-preference){{.pulse{{animation:glow 2.6s ease-in-out infinite alternate}}@keyframes glow{{to{{opacity:.42}}}} .shuttle{{animation:pass 10s linear infinite}}@keyframes pass{{0%{{transform:translateX(-120px)}}80%,100%{{transform:translateX(1220px)}}}}}}</style>
<defs><pattern id="warp" width="5" height="5" patternUnits="userSpaceOnUse"><path stroke="#ffeede" opacity=".08" d="M0 1H5"/><path stroke="#000" opacity=".14" d="M1 0V5"/></pattern>
<pattern id="trim" width="60" height="24" patternUnits="userSpaceOnUse"><rect width="60" height="24" fill="{RED}"/><path fill="{GOLD}" d="M0 24V18H8V12H15V6H23V0H37V6H45V12H52V18H60V24Z"/><path fill="{NAVY}" d="M16 24V18H23V12H37V18H44V24Z"/></pattern>
<pattern id="ends" width="18" height="6" patternUnits="userSpaceOnUse"><path d="M0 2H18" stroke="#d1b89e" stroke-width="2"/></pattern></defs>{b}</svg>'''
def hem(w,h,b,rim=12):
    out=rect(0,4,w,h-8,'url(#ends)')+rect(16,0,w-32,h,RED)+rect(24,0,w-48,h,CREAM)+rect(30,0,w-60,h,NAVY)+b
    for offset in [0,h-rim]:
        out+=rect(30,offset,w-60,rim,CREAM)+rect(30,offset+3,w-60,rim-6,RED)
    return out+rect(16,0,w-32,h,'url(#warp)')
def motif(x,y,u,key,amount,primary=GOLD,n=9):
    """Mirror a seeded eighth of a tile. More activity unlocks additional stitches."""
    seed=sha256(str(key).encode()).digest()
    palette=[primary,CREAM,TEAL,RED,GOLD,BLUE]
    density=min(9,amount.bit_length()+2)
    paths={}
    for i in range(-n,n+1):
        for j in range(-n,n+1):
            a,b=sorted([abs(i),abs(j)])
            k=a+b
            v=seed[(a*7+b)%32]
            if k==0:c=CREAM
            elif k==1:c=primary
            elif not amount:continue
            elif k>n:
                if k>n+1 and b-a<=1 and b<n and v%10<density:c=primary
                else:continue
            elif k==n:c=primary
            elif k==n-1:c=CREAM
            elif k==n-2:continue
            elif a==0 or a==b:c=palette[(k//2+seed[0])%6]
            elif v%10<density:c=palette[(v+k)%6]
            else:continue
            paths.setdefault(c,[]).append(f'M{i} {j}h1v1h-1Z')
    body=''.join(f'<path fill="{c}" d="{"".join(d)}"/>' for c,d in paths.items())
    return f'<g transform="translate({x-u/2} {y-u/2}) scale({u})">{body}</g>'
