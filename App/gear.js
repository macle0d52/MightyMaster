// Read-only reference. Browsing never changes the editor selection or MIDI state.
const Gear=(()=>{
 const names={R:'Likely inspiration',F:'Family comparison',T:'Effect type'};
 const key=(slot,name)=>slot+'|'+name;
 const lookup=new Map();
 let entries=[],selected,showTimer,hideTimer,anchor;
 const get=(s,m)=>lookup.get(key(s.slot,m.name));
 const text=(tag,cls,value)=>make(tag,cls,value);
 function button(label,fn){
  const b=make('button','',label);b.type='button';b.onclick=fn;return b
 }
 function link(label,href){
  const a=text('a','',label);a.href=href;a.target='_blank';a.rel='noreferrer noopener';return a
 }
 function title(e){
  const el=make('div','gearTitle');
  el.style.setProperty('--gear',colors[slots.findIndex(s=>s.slot===e.slot)]);
  el.append(text('span','eyebrow',e.slot+' / '+names[e.kind]),text('h3','',e.name),text('div','gearAlias',e.ref));
  if(e.history)el.append(text('small','gearHistory',e.history[0]));
  return el
 }
 function field(label,value){
  const p=make('p');p.append(text('b','',label+'  '),document.createTextNode(value));return p
 }
 function closePeek(){
  clearTimeout(showTimer);clearTimeout(hideTimer);anchor=null;$('gearPeek').hidden=true
 }
 function leave(){
  clearTimeout(showTimer);clearTimeout(hideTimer);hideTimer=setTimeout(closePeek,260)
 }
 function peek(node,e){
  if(!node.isConnected||document.querySelector('dialog[open]'))return;
  const box=$('gearPeek'),r=node.getBoundingClientRect();
  anchor=node;
  box.replaceChildren(title(e),text('p','',e.sound),field('Best for',e.use),field('Try with',e.pair),
   button('Open full guide  →',()=>open(e)));
  box.hidden=false;
  const h=box.offsetHeight,w=box.offsetWidth,gap=7;
  let x=r.left+(r.width-w)/2,y=r.bottom+gap;
  if(y+h>innerHeight-8){
   if(r.top>h+gap)y=r.top-h-gap;
   else{x=r.right+w+gap<innerWidth?r.right+gap:r.left-w-gap;y=(innerHeight-h)/2}
  }
  box.style.left=Math.max(8,Math.min(x,innerWidth-w-8))+'px';
  box.style.top=Math.max(8,Math.min(y,innerHeight-h-8))+'px'
 }
 function schedule(node,e){
  if(!e||!matchMedia('(hover:hover)').matches)return;
  closePeek();showTimer=setTimeout(()=>peek(node,e),420)
 }
 function hideOnExit(event){
  if(event.relatedTarget?.closest?.('#gearPeek')){clearTimeout(hideTimer);return}
  leave()
 }
 function describe(e){
  selected=e;
  const article=$('gearEntry'), copy=make('div');
  copy.append(title(e),text('p','',e.sound),field('Best for',e.use));
  const knobs=make('dl','gearKnobs');
  for(const [name,note] of Object.entries(e.knobs)){
   knobs.append(text('dt','',name),text('dd','',note))
  }
  const pair=make('div','gearPair');
  for(const name of e.pair.split(' + ')){
   const other=entries.find(x=>x.name===name&&x.slot!==e.slot);
   if(other)pair.append(button(other.name+'  ↗',()=>open(other)));
   else pair.append(text('span','',name))
  }
  const sources=make('div','gearSources');
  sources.append(text('p','',e.kind==='R'?
   'Based on a matching name in the unofficial Mighty Plug Pro guide. The exact Mighty Air circuit is unconfirmed.':
   e.kind==='F'?'A tonal comparison. The exact hardware model is unconfirmed.':
   'This entry describes an effect type.'),
   link('NUX Mighty Air','https://nuxaudio.com/product/mightyair/'),' · ',
   link('Plug/Air model list','https://nuxaudio.com/product/mightyplug/'),' · ',
   link('Plug Pro reference · Blrfl Labs','https://www.blrfl.com/flotsam/mpp-reference.pdf'));
  if(e.history)sources.prepend(link('Original equipment · '+e.ref,e.history[1]));
  article.replaceChildren(copy,text('h4','','Try with'),pair,text('p','listenNote',e.tip),text('h4','','Controls'),knobs,sources);
  article.scrollTop=0;
  for(const b of $('gearList').children)b.setAttribute('aria-current',String(b.dataset.key===key(e.slot,e.name)))
 }
 function results(keep=false){
  const query=$('gearSearch').value.toLowerCase().trim().split(/\s+/),filter=$('gearFilter').value;
  const rows=entries.filter(e=>(!filter||e.slot===filter)&&query.every(t=>
   [e.name,e.ref,e.use,e.slot].join(' ').toLowerCase().includes(t)));
  $('gearCount').textContent=rows.length+' / '+entries.length;
  const list=$('gearList');list.replaceChildren();
  for(const e of rows){
   const b=button('',()=>describe(e));
   b.dataset.key=key(e.slot,e.name);
   b.append(text('b','',e.name),text('span','',e.slot),text('small','',e.ref));
   list.append(b)
  }
  if(rows.length){
   describe(keep&&rows.includes(selected)?selected:rows[0]);
   list.querySelector('[aria-current=true]')?.scrollIntoView({block:'nearest',inline:'nearest'})
  }else $('gearEntry').replaceChildren(text('p','','No matching gear. Try another model or clear the filter.'))
 }
 function open(e){
  closePeek();selected=e;
  const book=$('gearBook');
  if(!book.open)book.showModal();
  $('gearSearch').value='';$('gearFilter').value='';results(true)
 }
 function show(s,m){
  closePeek();
  const e=get(s,m),ref=$('gearRef');
  if(!e)return;
  ref.hidden=false;ref.textContent=(e.kind==='T'?'': '≈ ')+e.ref+'  ↗';
  ref.onclick=()=>open(e)
 }
 function option(s,m,current){
  const e=get(s,m);
  return !e||current?m.name:m.name+'  ·  '+(e.kind==='T'?'':'≈ ')+e.ref
 }
 async function init(){
  const info=await api('gear');entries=info.entries;
  for(const e of entries)lookup.set(key(e.slot,e.name),e);
  const current=()=>get(slots[block],model(slots[block]));
  $('gearOpen').disabled=false;$('gearOpen').onclick=()=>open(current());
  $('closeBook').onclick=()=>$('gearBook').close();
  $('gearSearch').oninput=()=>results();
  $('gearFilter').replaceChildren(new Option('All blocks',''),...slots.map(s=>new Option(s.slot+' · '+s.label,s.slot)));
  $('gearFilter').onchange=()=>results();
  const chain=$('chain'), box=$('gearPeek');
  chain.addEventListener('pointerover',event=>{
   const tile=event.target.closest('.tile');
   if(!tile||tile.contains(event.relatedTarget)||event.pointerType==='touch')return;
   const s=slots.find(s=>s.slot===tile.dataset.slot);schedule(tile,get(s,model(s)))
  });
  chain.addEventListener('pointerout',event=>{
   const tile=event.target.closest('.tile');
   if(tile&&!tile.contains(event.relatedTarget))hideOnExit(event)
  });
  const infoBox=document.querySelector('.modelinfo');
  infoBox.onpointerenter=e=>{if(e.pointerType!=='touch')schedule(infoBox,current())};
  infoBox.onpointerleave=hideOnExit;
  box.onpointerenter=()=>clearTimeout(hideTimer);box.onpointerleave=leave;
  document.addEventListener('pointerdown',e=>{if(!box.contains(e.target))closePeek()});
  window.addEventListener('keydown',e=>{if(e.key==='Escape')closePeek()});
  window.addEventListener('scroll',()=>{if(anchor)closePeek()});window.addEventListener('resize',closePeek);
  if(card){
   show(slots[block],model(slots[block]));
   for(const [i,opt] of Array.from($('model').options).entries())
    opt.textContent=option(slots[block],slots[block].models[i],opt.selected)
  }
 }
 return {init,option,show}
})();
