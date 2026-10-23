"""Render portable architecture SVGs without browser-side diagram dependencies."""
from html import escape
from common import ROOT


def canvas(width,height):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img"><title>SmartScale source-level architecture</title><defs><marker id="arrow" markerWidth="9" markerHeight="9" refX="8" refY="4" orient="auto"><path d="M0 0L8 4L0 8" fill="none" stroke="#527884" stroke-width="1.5"/></marker></defs><rect width="100%" height="100%" rx="14" fill="#f6fafb"/>']


def text(parts,x,y,label,size=20,color='#173f4b',weight=400,anchor='middle'):
    parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="Arial,sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(label)}</text>')


def box(parts,x,y,w,h,title,lines):
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="white" stroke="#b9d2da" stroke-width="2"/>')
    text(parts,x+w/2,y+35,title,22,weight=700)
    for i,line in enumerate(lines): text(parts,x+w/2,y+65+i*25,line,18,color='#526d77')


def arrow(parts,points):
    parts.append(f'<polyline points="{points}" fill="none" stroke="#527884" stroke-width="2" marker-end="url(#arrow)"/>')


def save(parts,name):
    (ROOT/'docs/assets'/name).write_text(''.join(parts)+'</svg>')


def generate():
    p=canvas(1200,880)
    text(p,600,42,'SMARTSCALE · SOURCE-LEVEL COMPONENT MAP',23,weight=700)
    nodes=[(40,80,'Host observations',['psutil CPU / RAM','Disk, network, processes']),(440,80,'Collector and buffer',['Samples → summaries','Background collection thread']),(840,80,'SQLite history',['Metrics and events','Raw / hourly / daily state']),
    (40,285,'Decision policy',['Threshold classification','Consecutive-state debounce']),(440,285,'Latest summary',['Shared dictionary','Access guarded by a lock']),(840,285,'Advisory context',['History and recent events','Prompt assembly']),
    (40,490,'Notification adapters',['Telegram / Slack / Discord','Recommendation delivery']),(440,490,'Hourly scheduler',['Latest-summary consumer','Periodic analysis callback']),(840,490,'AI client',['Provider dispatch and validation','Retry / fallback / event logging']),
    (40,695,'Telegram callback',['Operator interaction','Approval-to-action boundary']),(440,695,'Cloud action adapter',['DigitalOcean plan operations','Dry-run / provider request']),(840,695,'Flask interface',['Authenticated HTML / JSON','React metrics/events contract'])]
    for x,y,title,lines in nodes: box(p,x,y,320,125,title,lines)
    for points in ('360,142 440,142','760,142 840,142','600,205 600,285','440,195 400,195 400,250 200,250 200,285','1000,205 1000,285','600,410 600,490','760,552 840,552','1000,410 1000,490','840,605 790,605 790,660 200,660 200,615','200,410 200,490','200,615 200,695','360,757 440,757','1160,142 1182,142 1182,757 1160,757'): arrow(p,points)
    text(p,600,855,'Source relationships describe implementation contracts; deployment and live integration are unverified.',18,color='#526d77')
    save(p,'architecture-components.svg')
    p=canvas(1200,610)
    names=['Collector','SQLite','Scheduler','AI client','Provider','Notifier'];xs=[110,305,500,695,890,1085]
    for x,name in zip(xs,names):
        box(p,x-85,28,170,65,name,[])
        p.append(f'<line x1="{x}" y1="93" x2="{x}" y2="560" stroke="#c4d7dd" stroke-dasharray="7 6"/>')
    messages=[(0,1,'Persist summary'),(0,2,'Callback: latest summary'),(2,3,'Scheduled recommendation'),(3,1,'Read historical context'),(3,4,'Request if local budget permits'),(4,3,'Response / failure'),(3,1,'Record analysis / fallback event'),(3,2,'Validated advice or fallback'),(2,5,'Deliver recommendation')]
    for row,(start,end,label) in enumerate(messages):
        y=135+row*46;arrow(p,f'{xs[start]},{y} {xs[end]},{y}');text(p,(xs[start]+xs[end])/2,y-9,label,16)
    text(p,600,590,'Parsing, validation and bounded retries occur inside the AI client; local throttling bypasses the provider request.',17,color='#526d77')
    save(p,'architecture-analysis-cycle.svg')
    p=canvas(1200,245)
    box(p,35,50,300,110,'Raw observations',['Recent metric detail'])
    box(p,450,50,300,110,'Hourly summaries',['Mean / P95 / maximum'])
    box(p,865,50,300,110,'Daily summaries',['Coarser historical view'])
    arrow(p,'335,105 450,105');arrow(p,'750,105 865,105')
    text(p,600,205,'Cleanup changes time resolution. Advisory events remain outside telemetry retention.',20,color='#526d77')
    save(p,'architecture-retention.svg')


if __name__=='__main__': generate()
