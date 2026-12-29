"""Render a blue contribution snake from the public GitHub calendar."""
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

WEEKS = 26
PALETTES = {
    'light': ('f3f8ff', 'e8f1ff', '0b2044', '405c85', '1761da',
              ['dae7fa','9ccaff','539bfd','1d68ed','063db9'],
              ['9ebff9','7db0ff','598ff7','3175f0','135bed','0b3ccd']),
    'dark': ('0c1930', '102650', 'edf6ff', 'afc9ee', '78bdff',
             ['1c375f','2559ab','287ff4','49afff','99e2ff'],
             ['234da3','2966d2','317af1','389ffc','47c3ff','8fe9ff'])
}


def download():
    query = """query($name: String!) {
      user(login: $name) { contributionsCollection {
        contributionCalendar { weeks { contributionDays {
          date contributionCount contributionLevel
        } } }
      } }
    }"""
    body = dict(query=query, variables={'name': os.environ['GITHUB_REPOSITORY_OWNER']})
    request = Request('https://api.github.com/graphql', json.dumps(body).encode(),
                      headers={'Content-Type':'application/json',
                               'Authorization':'Bearer '+os.environ['GITHUB_TOKEN']})
    with urlopen(request, timeout=35) as stream:
        result = json.load(stream)
    if result.get('errors'):
        raise RuntimeError('Cannot read contribution calendar')
    weeks = result['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
    levels = ['NONE','FIRST_QUARTILE','SECOND_QUARTILE','THIRD_QUARTILE','FOURTH_QUARTILE']
    return [(d['date'],d['contributionCount'],levels.index(d['contributionLevel']))
            for w in weeks for d in w['contributionDays']]


def calendar(rows):
    by_date = {date.fromisoformat(day):(int(n),int(level)) for day,n,level in rows}
    end = max(by_date)
    start = end - timedelta(days=(end.weekday()+1)%7 + 7*(WEEKS-1))
    grid = {}
    for i in range((end-start).days+1):
        n, level = by_date[start+timedelta(days=i)]
        if n < 0 or not 0 <= level <= 4 or bool(n) != bool(level):
            raise ValueError('Invalid contribution data')
        grid[divmod(i,7)] = (n,level)
    return start, end, grid


def route(grid):
    # Pick the best direction per column using dynamic programming.
    # A vertical run enters at one edge of its active interval and
    # never doubles back. Prefer gentle turns in completely empty spans.
    spans = []
    for x in range(WEEKS):
        occupied = [y for y in range(7) if grid.get((x,y),(0,0))[0]]
        spans.append((min(occupied),max(occupied)) if occupied else None)
    options = {y:(abs(y-4)*2,[(x,y) for x in range(-7,0)]) for y in range(7)}
    for x,span in enumerate(spans):
        next_options = {}
        for entry,(cost,path) in options.items():
            for end in range(7):
                lo,hi = sorted((entry,end))
                if span and (lo>span[0] or hi<span[1]):
                    continue
                target = {1:1,5:4,11:2,15:5,20:3}.get(x)
                penalty = abs(end-target)*3 if target is not None and not span else 0
                score = cost+hi-lo+penalty
                if end in next_options and next_options[end][0]<=score:
                    continue
                step = 1 if end>=entry else -1
                segment = [(x,y) for y in range(entry,end+step,step)]
                next_options[end] = score,path+segment
        options = next_options
    _,path = min(options.values())
    path.extend((x,path[-1][1]) for x in range(WEEKS,WEEKS+8))
    return path


def render(rows, mode, language='zh'):
    start,end,grid=calendar(rows)
    bg,bg2,fg,dim,accent,dots,body=PALETTES[mode]
    total=sum(n for n,_ in grid.values())
    days=sum(bool(n) for n,_ in grid.values())
    track=route(grid)
    ticks=len(track)+9
    duration=round(max(9,ticks*.16),2)
    def pos(x,y):
        return 299+24*x,67+24*y
    def at(i):
        return f'{100*i/ticks:.3f}%'
    def text(x,y,size,weight,fill,value):
        return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="#{fill}">{value}</text>'
    label=f'{start} – {end} · {total} contributions · {days} active days'
    css=[]
    tiles=[]
    for (x,y),(n,level) in grid.items():
        a,b=pos(x,y)
        tiles.append(f'<rect x="{a-9}" y="{b-9}" width="18" height="18" rx="4" fill="#{dots[0]}"/>')
        if not n:
            continue
        eaten=next(i for i,(u,v) in enumerate(track) if int(u)==x and v==y)
        css.append(f'@keyframes eat{eaten}{{0%,{at(eaten-1)},100%{{opacity:1}}{at(eaten)},98%{{opacity:0}}}}')
        tiles.append(f'<rect class="motion" style="animation-name:eat{eaten}" x="{a-9}" y="{b-9}" width="18" height="18" rx="4" fill="#{dots[level]}"/>')
    frames=[]
    for i,(x,y) in enumerate(track):
        a,b=pos(x,y)
        frames.append(f'{at(i)}{{transform:translate({a:g}px,{b}px)}}')
    frames.append(frames[-1].replace(at(len(track)-1),'100%'))
    css.append('@keyframes slither{'+''.join(frames)+'}')
    snake=[]
    for j,c in enumerate(body):
        delay=(len(body)-1-j-17)*duration/ticks
        size=15+j*1.2
        eyes='<circle cx="4" cy="-4" r="1.65"/><circle cx="4" cy="4" r="1.65"/>' if j==5 else ''
        snake.append(f'<g class="motion" style="animation-name:slither;animation-delay:{delay:.4f}s" fill="#071a36"><rect x="{-size/2}" y="{-size/2}" width="{size}" height="{size}" rx="5" fill="#{c}"/>{eyes}</g>')
    headings=[]
    previous=None
    for x in range(WEEKS):
        month=(start+timedelta(weeks=x)).strftime('%b')
        if month!=previous and x<WEEKS-1:
            if x or (start+timedelta(days=13)).month==start.month:
                headings.append(text(pos(x,0)[0]-9,39,16,500,dim,month))
        previous=month
    legend=''.join(f'<rect x="{38+i*25}" y="195" width="18" height="18" rx="4" fill="#{c}"/>' for i,c in enumerate(dots))
    if language == 'en':
        heading = f'Last {WEEKS} weeks'
        active = f"{days} active day" if days == 1 else f"{days} active days"
    else:
        heading = f'近 {WEEKS} 周的贡献'
        active = f'{days} 个活跃日'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 256" width="960" height="256" role="img" aria-label="{label}" font-family="-apple-system, BlinkMacSystemFont, Helvetica Neue, Arial, sans-serif">
<title>{label}</title>
<defs>
<linearGradient id="sky" x2="1" y2=".32"><stop stop-color="#{bg}"/><stop offset="1" stop-color="#{bg2}"/></linearGradient>
<clipPath id="board"><rect x="277" y="48" width="637" height="181"/></clipPath>
</defs>
<style>.motion{{animation:{duration}s linear {-17*duration/ticks:.4f}s infinite}}{''.join(css)}
@media(prefers-reduced-motion:reduce){{.motion{{animation:none!important}}.snake{{display:none}}}}
</style>
<rect width="960" height="256" rx="18" fill="url(#sky)"/>
{text(36,53,19,500,dim,heading)}
{text(33,127,66,650,fg,str(total))}
{text(37,164,20,500,accent,active)}
{legend}
<path d="M249 38V218" stroke="#{dots[0]}" stroke-width="1.5"/>
{''.join(headings)}
{''.join(tiles)}
<g class="snake" clip-path="url(#board)">{''.join(snake)}</g>
</svg>"""


if __name__ == '__main__':
    rows=json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv)>1 else download()
    out=Path('generated')
    out.mkdir(exist_ok=True)
    for mode in PALETTES:
        (out/f'snake-{mode}.svg').write_text(render(rows,mode),encoding='utf-8')
        (out/f'snake-en-{mode}.svg').write_text(render(rows,mode,'en'),encoding='utf-8')
