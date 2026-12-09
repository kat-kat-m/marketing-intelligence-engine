"""Integrated day cells with spanning campaign ribbons (Streamlit CCv2)."""
import calendar
import streamlit as st
from channel_icons import channel_svg

CSS = """
.calendar-scroll {overflow-x:auto;padding:2px 1px 10px;font-family:var(--st-font,sans-serif);color:#26394a}
.month-grid {min-width:840px}
.calendar-week {display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px;margin-bottom:14px;position:relative}
.day-background {border:1px solid #bfd0d0;border-radius:12px;background:#f3f6f5;z-index:0;min-height:170px}
.day-heading {font-size:14px;font-weight:700;padding:12px 12px 0;z-index:1;align-self:start}
.outside {color:#8798a5}
.ribbon {border:0;text-align:left;font:600 13px/20px var(--st-font,sans-serif);height:32px;padding:6px 12px;z-index:2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;cursor:pointer;background:#f1c775;color:#5b3500;box-shadow:inset 0 -2px 0 #0000000d}
.ribbon.brand {background:#c9dff6;color:#234766}
.ribbon.event {background:#bce6d5;color:#164c3c}
.day-entries {display:flex;flex-direction:column;gap:8px;padding:0 10px 12px;z-index:1;min-height:115px;min-width:0}
.calendar-entry {border:1px solid #bfd0d0;border-radius:9px;background:white;color:#26394a;text-align:left;font:400 13px/1.5 var(--st-font,sans-serif);padding:9px 10px;cursor:pointer;overflow-wrap:anywhere}
.calendar-entry svg {width:15px;height:15px;vertical-align:-2px;margin-right:5px;flex-shrink:0}
.calendar-entry:hover {border-color:#315b6c;background:#eef5f2}
.calendar-entry:focus-visible,.ribbon:focus-visible {outline:3px solid #315b6c;outline-offset:2px}
"""

JS = """
export default function({data,parentElement,setTriggerValue}) {
  const root=parentElement.querySelector('#month-root');
  root.replaceChildren();
  const grid=document.createElement('div');grid.className='month-grid';root.append(grid);
  for (const week of data.weeks) {
    const box=document.createElement('section');box.className='calendar-week';
    box.setAttribute('aria-label','Week beginning '+week.days[0].date);
    const layers=data.overlays.filter(b=>b.start<=week.days[6].date && b.end>=week.days[0].date);
    const lastRow=layers.length+2;
    box.style.gridTemplateRows='38px '+layers.map(()=> '32px').join(' ')+' minmax(130px,auto)';
    week.days.forEach((day,i)=>{
      const bg=document.createElement('div');bg.className='day-background';
      bg.style.gridColumn=String(i+1);bg.style.gridRow='1 / '+String(lastRow+1);box.append(bg);
      const heading=document.createElement('div');heading.className='day-heading'+(day.in_month?'':' outside');
      heading.textContent=day.label;heading.style.gridColumn=String(i+1);heading.style.gridRow='1';box.append(heading);
      const entries=document.createElement('div');entries.className='day-entries';
      entries.style.gridColumn=String(i+1);entries.style.gridRow=String(lastRow);
      for (const entry of day.entries) {
        const button=document.createElement('button');button.type='button';button.className='calendar-entry';
        button.setAttribute('aria-label',entry.channel+' '+entry.topic);
        button.title=entry.channel+' · '+day.date+' · Open proposal';
        const icon=document.createElement('span');icon.innerHTML=data.icons[entry.channel]||'';
        icon.setAttribute('aria-hidden','true');button.append(icon);
        button.append(document.createTextNode(entry.topic));
        button.onclick=()=>setTriggerValue('entry',entry.id);entries.append(button);
      }
      box.append(entries);
    });
    layers.forEach((brief,index)=>{
      const first=week.days.findIndex(d=>d.date>=brief.start);
      const left=first<0?0:first;
      let right=6;
      while(right>=left && week.days[right].date>brief.end) right--;
      if (right<left)return;
      const before=brief.start<week.days[0].date,after=brief.end>week.days[6].date;
      const ribbon=document.createElement('button');ribbon.type='button';
      ribbon.className='ribbon '+(brief.kind==='Sale'?'sale': ['Launch','Business event'].includes(brief.kind)?'event':'brand');
      ribbon.style.gridColumn=String(left+1)+' / '+String(right+2);
      ribbon.style.gridRow=String(index+2);
      ribbon.style.borderRadius=(before?'0':'7px')+' '+(after?'0':'7px')+' '+(after?'0':'7px')+' '+(before?'0':'7px');
      ribbon.textContent=(before?'‹ ':'')+brief.name+(after?' ›':'');
      ribbon.title=brief.name+' · '+brief.start+' to '+brief.end;
      ribbon.setAttribute('aria-label',ribbon.title);
      ribbon.onclick=()=>setTriggerValue('campaign',brief.id);box.append(ribbon);
    });
    grid.append(box);
  }
}
"""

_MONTH = st.components.v2.component('integrated_month_calendar',html='<div id="month-root" class="calendar-scroll"></div>',css=CSS,js=JS)


def month_data(entries,overlays,year=2026,month=11):
    weeks=[]
    for week in calendar.Calendar().monthdatescalendar(year,month):
        weeks.append(dict(days=[dict(date=day.isoformat(),label=day.strftime('%a %d') if day.month==month else day.strftime('%b %d'),in_month=day.month==month,
                                    entries=[e for e in entries if e['date']==day.isoformat()]) for day in week]))
    return dict(weeks=weeks,overlays=overlays,icons={e['channel']:channel_svg(e['channel']) for e in entries})


def render_month(entries,overlays):
    return _MONTH(data=month_data(entries,overlays),key='integrated-month',on_entry_change=lambda:None,on_campaign_change=lambda:None)


@st.dialog('Campaign or event',width='large')
def show_calendar_context(brief):
    st.subheader(brief['name'])
    st.caption(brief['start']+' to '+brief['end']+' · '+brief.get('scope','Global'))
    st.write(brief.get('message',''))
    if brief.get('media'):st.write('Media: '+', '.join(brief['media']))
    if brief.get('restrictions'):st.write('Terms and restrictions: '+brief['restrictions'])
