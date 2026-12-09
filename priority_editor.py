"""Accessible drag ordering for the planner's flexible priorities."""
import streamlit as st
from planner import DEFAULT_PRIORITIES

DEFAULT_ORDER=list(DEFAULT_PRIORITIES)
LABELS={'sale':'Sale commitments','launch':'Product launches','opportunities':'Product & sales opportunities','signals':'Relevant market signals'}
DETAILS={'sale':'Support active offers and promotional periods.','launch':'Introduce products when bookings open.','opportunities':'Use capacity and booking patterns to find an angle.','signals':'Use relevant evidence to fill editorial gaps.'}

CSS="""
.priority-list{display:flex;flex-direction:column;gap:9px;font-family:var(--st-font,sans-serif)}
.priority-item{display:flex;align-items:center;gap:12px;background:#fff;border:1px solid #bfd0d0;border-radius:12px;padding:14px;color:#26394a}
.priority-item.dragging{opacity:.5}.priority-item.drop-target{border-color:#315b6c;background:#eef5f2}
.priority-grip{color:#8a99a5;font-size:21px;cursor:grab;user-select:none}
.priority-number{display:grid;place-items:center;background:#e4eeeb;color:#315b6c;font-size:18px;font-weight:800;border-radius:10px;width:38px;height:38px;flex-shrink:0}
.priority-copy{flex:1;min-width:0}.priority-title{font-size:15px;font-weight:700}.priority-description{font-size:12px;color:#627584;margin-top:3px;line-height:1.4}
.priority-actions{display:flex;gap:4px}.priority-actions button{border:1px solid #bfd0d0;border-radius:7px;background:white;color:#315b6c;cursor:pointer;width:30px;height:32px;font-size:16px}.priority-actions button:disabled{opacity:.3;cursor:default}
.priority-actions button:focus-visible{outline:3px solid #315b6c;outline-offset:2px}
.priority-reset{margin:10px 0 0;padding:7px 0;background:none;border:0;color:#315b6c;cursor:pointer;text-decoration:underline;font:inherit;font-size:12px}
"""
JS="""
export default function({data,parentElement,setStateValue}){
 const root=parentElement.querySelector('#priority-root');root.replaceChildren();
 let order=[...data.order],dragged=null;
 const update=(from,to)=>{if(from===to)return;const next=[...order];const [item]=next.splice(from,1);next.splice(to,0,item);setStateValue('order',next)};
 const list=document.createElement('div');list.className='priority-list';list.setAttribute('role','list');root.append(list);
 order.forEach((id,index)=>{
  const row=document.createElement('div');row.className='priority-item';row.draggable=true;row.setAttribute('role','listitem');
  const grip=document.createElement('span');grip.className='priority-grip';grip.textContent='⠿';grip.setAttribute('aria-hidden','true');row.append(grip);
  const rank=document.createElement('span');rank.className='priority-number';rank.textContent=String(index+1).padStart(2,'0');row.append(rank);
  const copy=document.createElement('div');copy.className='priority-copy';
  const title=document.createElement('div');title.className='priority-title';title.textContent=data.labels[id];copy.append(title);
  const description=document.createElement('div');description.className='priority-description';description.textContent=data.descriptions[id];copy.append(description);row.append(copy);
  const actions=document.createElement('div');actions.className='priority-actions';
  for(const [symbol,delta,word] of [['↑',-1,'up'],['↓',1,'down']]){
   const button=document.createElement('button');button.type='button';button.textContent=symbol;button.disabled=index+delta<0||index+delta>=order.length;
   button.setAttribute('aria-label','Move '+data.labels[id]+' '+word);button.onclick=()=>update(index,index+delta);actions.append(button);
  }row.append(actions);
  row.ondragstart=e=>{dragged=index;row.classList.add('dragging');e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',id)};
  row.ondragover=e=>{e.preventDefault();row.classList.add('drop-target')};row.ondragleave=()=>row.classList.remove('drop-target');
  row.ondrop=e=>{e.preventDefault();if(dragged!==null)update(dragged,index)};
  row.ondragend=()=>{dragged=null;row.classList.remove('dragging')};list.append(row);
 });
 const reset=document.createElement('button');reset.className='priority-reset';reset.textContent='Restore recommended order';reset.onclick=()=>setStateValue('order',data.defaultOrder);root.append(reset);
}
"""
_EDITOR=st.components.v2.component('planning_priority_order',html='<div id="priority-root"></div>',css=CSS,js=JS)


def valid_order(order):
    return isinstance(order,list) and all(isinstance(item,str) for item in order) and len(order)==len(DEFAULT_ORDER) and set(order)==set(DEFAULT_ORDER)


def render_priorities(store):
    saved=store.get('priority_order',DEFAULT_ORDER)
    result=_EDITOR(data=dict(order=saved,labels=LABELS,descriptions=DETAILS,defaultOrder=DEFAULT_ORDER),key='planning-priorities',on_order_change=lambda:None)
    if result.order is not None and valid_order(result.order) and result.order!=saved:
        store.put('priority_order',result.order)
        st.rerun()
    return store.get('priority_order',DEFAULT_ORDER)
