'use strict';
const $=id=>document.getElementById(id);
const paths={
 settings:'M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10M7 4h4v4H7zM13 10h4v4h-4zM7 16h4v4H7z',
 trash:'M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6m4-6v6',
 upload:'M12 16V3m-5 5 5-5 5 5 M4 14v6h16v-6',
 download:'M12 3v13m-5-5 5 5 5-5 M4 15v5h16v-5',
 save:'M4 3h13l4 4v14H3V3h1m3 0v6h10V3M7 21v-8h10v8',
 reset:'M4 4v6h6M4 10a8 8 0 1 1 1 7',
 star:'m12 2 3.1 6.5 7.1 1-5.1 5 1.2 7-6.3-3.4-6.3 3.4 1.2-7-5.1-5 7.1-1Z',
 library:'M4 4v16M9 4v16M14 5l5 15',
 power:'M12 2v9M6 5a9 9 0 1 0 12 0',
 undo:'M4 10h10a6 6 0 0 1 0 12M9 5l-5 5 5 5',redo:'M20 10H10a6 6 0 0 0 0 12M15 5l5 5-5 5',
 close:'m5 5 14 14M19 5 5 19'
};
function icon(name){return '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[name]+'"/></svg>'}
document.querySelectorAll('[data-icon]').forEach(b=>b.insertAdjacentHTML('afterbegin',icon(b.dataset.icon)));
const glyphs=[
 '<path d="M3 22h8l5-6 5 12 5-20 6 29 6-22 5 11 6-4h12M7 7h49M7 37h49"/>',
 '<rect x="17" y="2" width="30" height="40" rx="5"/><circle cx="25" cy="11" r="3.5"/><circle cx="39" cy="11" r="3.5"/><rect x="22" y="23" width="20" height="13" rx="2"/><path d="M12 18h5m30 0h5M27 29h10"/>',
 '<rect x="3" y="7" width="58" height="33" rx="5"/><path d="M22 7V4h20v3M3 27h58M10 32h44M10 36h44"/><circle cx="13" cy="17" r="3"/><circle cx="24" cy="17" r="3"/><circle cx="35" cy="17" r="3"/><path d="M48 15v5m6-5v5"/>',
 '<rect x="12" y="3" width="40" height="38" rx="4"/>'+[22,42].flatMap(x=>[13,31].map(y=>'<circle cx="'+x+'" cy="'+y+'" r="6.5"/><circle cx="'+x+'" cy="'+y+'" r="1.8"/>')).join(''),
 '<path d="M2 23Q10-6 18 23T34 23 50 23 62 20M2 30Q10 1 18 30T34 30 50 30 62 27"/>',
 '<path d="M3 34h5V9h8v25h7V15h8v19h7V21h8v13h7v-7h8v7"/>',
 '<path d="M5 16v12m6-19v26m6-30v34m6-30v26m6-22v18m6-14v10m6-15v20m6-17v14m6-11v8m6-6v4"/>'
];
const colors=['#7edfc1','#9cd782','#ffb360','#ff946d','#ae9ef4','#74c2fc','#f1a0c4'];
const prefix='nux://MightyAmp:';
const bytes=q=>Array.from(atob(q.slice(prefix.length)),c=>c.charCodeAt(0));
const encode=d=>prefix+btoa(String.fromCharCode(...d));
const make=(tag,cls,text)=>{let n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n};
const pressed=(el,v)=>el.setAttribute('aria-pressed',String(v));
let slots,cards,card,base,draft,block=2,viewA=false,undo=[],redo=[],tab='all',stars=new Set(),seq=0,timeout,notifyTimer,busy=false;
const embedded=!!document.querySelector('meta[name="tone-session"]');
function browserSettings(){
 const seed={};
 try{
  for(const [field,id] of Object.entries({liveQR:'guitarTone.liveQR',knobKeys:'guitarTone.knobKeys',
   syncKnobs:'mightyMaster.syncKnobs',showTiming:'guitarTone.showTiming'})){
   const value=localStorage.getItem(id);
   if(value==='on'||value==='off')seed[field]=value==='on'
  }
  const master=localStorage.getItem('guitarTone.master.v1');
  if(/^\d{1,3}$/.test(master)&&Number(master)<=100)seed.master=Number(master);
 }catch{notify('Some browser preferences could not be read.')}
 return seed
}
let pendingSettings={},saving=false;
async function persist(changes){
 if(embedded){notify('Changes apply to this tab only.');return}
 Object.assign(pendingSettings,changes);
 if(saving)return;
 saving=true;
 while(Object.keys(pendingSettings).length){
  const update=pendingSettings;pendingSettings={};
  try{await api('settings',{update})}
  catch{pendingSettings={...update,...pendingSettings};notify('Could not save Data/settings.json.');break}
 }
 saving=false
}
const same=(a,b)=>a.every((x,i)=>x===b[i]);
const dirty=()=>!!base&&!same(base,draft);
const unsaved=()=>!!card&&encode(draft)!==card.qr;
const displayed=()=>viewA&&comparison?comparison:card;
const data=()=>viewA?base:draft;
const locked=()=>viewA||base[1]===1||busy;
const model=(s,d=data())=>s.models[s.model===null?0:d[s.model]];
const on=(s,d=data())=>s.switch===null||d[s.switch]!==0;
function notify(msg){
 clearTimeout(notifyTimer);$('toast').textContent=msg;$('toast').hidden=false;
 notifyTimer=setTimeout(()=>$('toast').hidden=true,4500);
}
async function api(path,body){
 const options=body===undefined?{}:{keepalive:path==='settings'&&!!body.update,method:'POST',headers:{'X-Tone-Editor':'1'},body:body instanceof Blob?body:JSON.stringify(body)};
 if(window.origin==='null'){
  options.headers={'X-Tone-Session':document.querySelector('meta[name="tone-session"]').content};
  options.credentials='omit';options.redirect='error'
 }
 const r=await fetch('/api/'+path,options);
 const value=await r.json();if(!r.ok)throw Error(value.error||'Editor unavailable');return value
}
let liveQR=true;
$('qrLive').onclick=()=>{
 liveQR=!liveQR;
 $('qrLive').setAttribute('aria-checked',String(liveQR));
 persist({liveQR})
 if(liveQR||$('qr').hidden)QR()
};
$('generate').onclick=()=>QR(true);
function QR(manual=false){
 live?.progress();
 let local=++seq, text=encode(data());clearTimeout(timeout);
 $('generate').disabled=$('qrLive').disabled=false;
 $('qr').hidden=true;$('download').removeAttribute('href');$('download').setAttribute('aria-disabled','true');
 $('verified').className='';$('verified').removeAttribute('title');
 if(!liveQR&&!manual){
  $('verified').textContent='Manual';
  $('preview').dataset.message='Select Generate to create a QR';
  return
 }
 $('preview').dataset.message='';
 $('verified').textContent='Updating…';
 timeout=setTimeout(async()=>{
  try{
   const result=await api('preview',{qr:text});if(local!==seq)return;
   $('qr').src=result.png;$('qr').hidden=false;$('download').href=result.png;
   $('download').download=(displayed().title.replace(/[^\p{L}\p{N}]+/gu,'-')+(viewA?'-A':dirty()?'-B':'')+'.png');
   $('download').setAttribute('aria-disabled','false');
   $('verified').textContent='Verified';$('verified').className='ready';
   $('verified').title='QR decoded at full size and 232 × 232 px. Both match the preset data.';
  }catch(e){if(local===seq){$('verified').textContent='Failed';notify(e.message)}}
 },110)
}
function presetSection(c){
 if(c.section)return c.section;
 return c.slug.split('~')[0]==='master-of-puppets'?'Rhythm':'Other'
}
function metadata(c){
 if(c.slug==='recovered')return 'Recovered draft · This tab';
 if(c.liveCopy)return c.author;
 if(c.mightyAir)return 'Mighty Air · Channel snapshot';
 return [c.artist,c.saved?c.section:c.author,c.saved?c.output:c.variant?(presetSection(c)==='Rhythm'?'Rhythm · Experiment':'Experiment'):c.imported?'QR import':'Community'].filter(Boolean).join('  ·  ')
}
let startupMode='default',startupPreset='',lastPreset='';
function channelOne(){
 return cards.find(c=>c.mightyAir&&c.channel===1)||cards.find(c=>c.slug==='default-preset-1')||cards[0]
}
function startupControls(){
 const mode=$('startupMode'),preset=$('startupPreset'),help=$('startupHelp');
 mode.value=startupMode;
 const options=cards.map(c=>new Option([c.title,metadata(c)].filter(Boolean).join(' — '),c.slug));
 preset.replaceChildren(...options);
 const find=slug=>cards.find(c=>c.slug===slug);
 preset.value=(find(startupPreset)||find(card?.slug)||cards[0])?.slug||'';
 mode.querySelector('[value=specific]').disabled=!cards.length;
 function describe(){
  preset.hidden=mode.value!=='specific';
  const automatic=$('autoConnect').checked;
  $('startupAmpChannel').disabled=!automatic;
  const keep=$('keepPresetOnConnect').checked;
  mode.disabled=preset.disabled=automatic&&!keep;
  const priority=keep?'The editor keeps this preset when the amp connects.':
   'When Auto connect succeeds, the editor loads the preset from Startup amp channel.';
  if(mode.disabled){
   help.textContent=priority+' If the amp is unavailable, the startup preset stays open. Turn off Auto connect to change it.';
   return
  }
  if(mode.value==='specific'){
   help.textContent=find(startupPreset)?'Opens this preset on the next launch.':'Preset unavailable. Choose another or restore it from Trash.'
  }else if(mode.value==='last'){
   help.textContent='Reopens the last library preset. Unsaved edits are not restored.'
  }else{
   help.textContent='Opens '+(channelOne()?.title||'the first available preset')+'.'
  }
  help.textContent+=' '+priority
 }
 mode.onchange=preset.onchange=()=>{
  startupMode=mode.value;
  if(startupMode==='specific')startupPreset=preset.value;
  persist({startupMode,startupPreset});
  describe()
 };
 if(startupMode==='specific'&&!find(startupPreset))preset.selectedIndex=-1;
 describe()
}
let pickingBase = false, comparison = null;
function choose(c, original=null){
 if(!embedded&&!c.imported&&c.slug!==lastPreset&&cards.some(item=>item.slug===c.slug)){
  lastPreset=c.slug;
  persist({lastPreset})
 }
 live?.disable();
 comparison=original;
 card=c;base=bytes((original||c).qr);draft=bytes(c.qr);undo=[];redo=[];block=2;viewA=false;
 $('connect').disabled=false;
 $('title').textContent=c.title;$('credit').textContent=metadata(c);document.title=c.title+' · Mighty Master';
 $('count').textContent=cards.length;pressed($('star'),stars.has(c.slug));$('star').hidden=!!c.imported;
 const url=new URL(location.href);url.search='';if(!c.imported)url.searchParams.set('ref',c.slug);history.replaceState(null,'',url);
 redraw()
}
function confirmChange(action){
 if(!unsaved()){action();return}
 $('discard').onclick=()=>{$('confirm').close();action()};$('confirm').showModal()
}
function remember(prev){
 if(same(prev,draft))return;
 undo.push(prev.slice());if(undo.length>100)undo.shift();redo=[]
}
function change(fn){
 if(locked())return;const before=draft.slice();fn();remember(before);redraw();
 if(!same(before,draft))live?.send()
}
function toggle(i){
 const s=slots[i];if(s.switch===null)return;
 const initial=bytes(card.qr);
 change(()=>{draft[s.switch]=on(s)?0:initial[s.switch]||(initial[0]===11?127:1)})
}
const historyLocked=()=>busy||base[1]===1||(viewA&&!live?.armed());
function delayBpm(code){
 return (60000/delayTime(code)).toFixed(2)
}
function changeLabel(name,value){
 if(name==='Time')return delayBpm(value)+' BPM';
 const positions=positionsByName[name];
 if(!positions)return value;
 const nearest=nearestPosition(name,value);
 const label=positionLabels[name][positions.indexOf(nearest)];
 return (nearest===value?'':'≈ ')+(['Off','On'].includes(label)?label.toUpperCase():label)
}
function status(){
 $('star').hidden=!!displayed().imported||!cards.some(c=>c.slug===displayed().slug);
 if(comparison){
  const shown=displayed();
  pressed($('star'),stars.has(shown.slug));
  $('title').textContent=shown.title;
  $('credit').textContent=(viewA?'A · ':'B · ')+metadata(shown)+' · '+shown.slug;
 }
 $('undo').disabled=historyLocked()||!undo.length;$('redo').disabled=historyLocked()||!redo.length;
 $('reset').disabled=historyLocked()||!unsaved();$('save').disabled=locked();
 $('original').disabled=!dirty();pressed($('original'),viewA);pressed($('edited'),!viewA);
 let diffs=[];
 for(const s of slots){
  if(on(s,base)!==on(s,draft))diffs.push(s.slot+(on(s,draft)?' OFF → ON':' ON → OFF'));
  const m=model(s,draft);
  if(m!==model(s,base))diffs.push(s.slot+' '+model(s,base).name+' → '+m.name);
  // Delay Time keeps the same scale across all four models.
  for(const p of m.controls)if((m===model(s,base)||p.offset===28)&&draft[p.offset]!==base[p.offset])
    diffs.push(s.slot+' '+p.name+' '+changeLabel(p.name,base[p.offset])+' → '+changeLabel(p.name,draft[p.offset]))
 }
 const diff=$('diff'),list=$('changeList');
 const changed=base[1]!==1&&dirty();
 diff.removeAttribute('tabindex');
 list.replaceChildren();
 if(!changed){diff.textContent=base[1]===1?'Early format · Read only':'No changes';return}
 if(!diffs.length)diffs.push('Stored values changed');
 diff.tabIndex=0;
 diff.textContent=diffs.length+(diffs.length===1?' change':' changes')+' · Hover to view';
 list.append(make('strong','','A · Original → B · Edit'),...diffs.map(line=>make('div','',line)))
}
const changes=$('diff').parentElement;
function placeChanges(){
 const list=$('changeList');
 if(!list.offsetWidth)return;
 const anchor=changes.getBoundingClientRect(),margin=12;
 const width=document.documentElement.clientWidth-2*margin;
 const above=anchor.top-margin,below=innerHeight-anchor.bottom-margin;
 // Use the fewest columns that fit above or below the trigger.
 for(let columns=1;columns<=Math.max(1,Math.floor(width/270));columns++){
  list.style.columnCount=columns;
  list.style.width=Math.min(width,columns*360)+'px';
  if(list.offsetHeight<=Math.max(above,below))break;
 }
 const left=anchor.left+(anchor.width-list.offsetWidth)/2;
 const top=list.offsetHeight<=below||below>=above?anchor.bottom:anchor.top-list.offsetHeight;
 list.style.left=Math.max(margin,Math.min(left,width+margin-list.offsetWidth))+'px';
 list.style.top=Math.max(margin,Math.min(top,innerHeight-margin-list.offsetHeight))+'px'
}
changes.onmouseenter=changes.onfocusin=()=>{changes.classList.remove('dismissed');placeChanges()};
new MutationObserver(placeChanges).observe($('changeList'),{childList:true});
window.addEventListener('resize',placeChanges);
window.addEventListener('scroll',placeChanges);
changes.onkeydown=e=>{if(e.key==='Escape')changes.classList.add('dismissed')};
function renderChain(){
 $('chain').replaceChildren();
 slots.forEach((s,i)=>{
  const m=model(s),active=on(s);
  const group=make('div','block'+(active?'':' off'));group.style.setProperty('--c',colors[i]);
  const btn=make('button','tile');btn.dataset.slot=s.slot;pressed(btn,i===block);
  btn.setAttribute('aria-label',s.label+' · '+m.name+(active?'':' (bypassed)'));
  btn.innerHTML='<span class="tag">'+s.slot+'</span><svg class="glyph" viewBox="0 0 64 44" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" fill="none" aria-hidden="true">'+glyphs[i]+'</svg>';
  btn.append(make('strong','',m.name));btn.onclick=()=>{block=i;redraw(false);$('chain').children[i].firstChild.focus({preventScroll:true})};
  group.append(btn);
  if(s.switch!==null){
   const led=make('button','led');led.innerHTML=icon('power');led.disabled=locked();
   led.title=s.slot+(active?' · Bypass':' · Enable');led.setAttribute('aria-label',led.title);pressed(led,active);
   led.onclick=()=>toggle(i);group.append(led)
  }
  $('chain').append(group)
 });
 $('active').textContent=slots.filter(s=>on(s)).length+' of 7 active'
}
function redraw(refresh=true){
 renderChain();const s=slots[block],m=model(s),active=on(s);
 document.documentElement.style.setProperty('--accent',colors[block]);
 $('slot').textContent=s.slot+' / '+s.label;
 $('model').parentElement.classList.toggle('ampPick',s.slot==='AMP');
 $('model').replaceChildren(...s.models.map((item,i)=>new Option(Gear.option(s,item,m===item),i,false,m===item)));
 Gear.show(s,m);
 $('model').disabled=locked()||s.model===null;
 $('power').hidden=s.switch===null;
 $('power').innerHTML=icon('power')+(active?'On':'Bypassed');
 pressed($('power'),active);$('power').disabled=locked()||s.switch===null;
 $('knobs').replaceChildren();$('knobs').style.setProperty('--n',m.controls.length);
 for(const p of m.controls)positionsByName[p.name]?modeControl(p):knob(p);
 live?.sync();status();if(refresh)QR()
}
$('model').onchange=()=>change(()=>{
 const s=slots[block];draft[s.model]=Number($('model').value);
 const initial=bytes(card.qr);
 for(const p of model(s).controls){
  if(draft[s.model]===initial[s.model])draft[p.offset]=initial[p.offset];
  else if(positionsByName[p.name])draft[p.offset]=nearestPosition(p.name,draft[p.offset])
  else if(draft[p.offset]>100)draft[p.offset]=50
 }
});
$('power').onclick=()=>toggle(block);
function recall(action){
 const before=data().slice();
 if(action==='original'||action==='edited'){
  const nextViewA=action==='original';
  if(viewA===nextViewA)return;
  viewA=nextViewA
 }else{
  if(historyLocked())return;
  viewA=false;
  if(action==='reset'){
   const previous=draft;
   draft=bytes(card.qr);remember(previous)
  }else{
   const [from,to]=action==='undo'?[undo,redo]:[redo,undo];
   if(from.length){to.push(draft);draft=from.pop()}
  }
 }
 redraw();
 if(!same(before,data()))live?.send()
}
for(const action of ['undo','redo','reset','original','edited'])$(action).onclick=()=>recall(action);
const positionsByName={Bright:[0,127],Contour:[0,64,127],Boost:[0,127],Mode:[0,127],Type:[0,32,64,96]};
const positionLabels={Bright:['Off','On'],Contour:['Vintage','Off','Modern'],Boost:['Off','On'],
 Mode:['Vibe','Chorus'],Type:['Cry','VX','Full','Talk']};
function nearestPosition(name,v){
 return positionsByName[name]?.reduce((a,b)=>Math.abs(b-v)<Math.abs(a-v)?b:a)??v
}
function modeControl(p){
 const k=p.offset,values=positionsByName[p.name],names=positionLabels[p.name];
 const host=make('div','control'),label=make('label','',p.name),group=make('div','modeChoices'),note=make('div','extra');
 const v=data()[k],selected=nearestPosition(p.name,v);
 host.classList.toggle('moved',v!==base[k]);
 label.id='modeLabel'+k;group.id='param'+k;
 group.setAttribute('role','group');group.setAttribute('aria-labelledby',label.id);
 // Some QR codes contain intermediate bytes. Only an explicit edit replaces them.
 if(v!==selected){
  note.textContent='Stored: '+v;
  note.title='Approximate selection. The original value is kept until you choose a setting.'
 }
 values.forEach((value,i)=>{
  const button=make('button','',names[i]);
  button.type='button';button.disabled=locked();
  pressed(button,value===selected);
  if(v!==selected&&value===selected){
   button.textContent='≈ '+names[i];button.title=note.title
  }
  button.onclick=()=>{
   if(locked()||value===data()[k])return;
   const focused=document.activeElement===button;
   change(()=>{draft[k]=value});
   if(focused)$('param'+k).children[i].focus({preventScroll:true})
  };
  group.append(button)
 });
 group.addEventListener('ampknob',()=>{
  const current=data()[k];
  host.classList.toggle('moved',current!==base[k]);
  note.textContent='';note.title='';
  values.forEach((value,i)=>{
   const button=group.children[i];
   button.textContent=names[i];button.title='';
   pressed(button,value===current)
  })
 });
 host.append(label,group,note);$('knobs').append(host)
}
const knobHint='Drag up or down, or scroll. Hold Shift for fine control.';
const knobKeys=$('knobKeys');
function configureKnob(el){
 el.tabIndex=knobKeys.checked&&el.getAttribute('aria-disabled')!=='true'?0:-1;
 if(el.tabIndex<0&&el===document.activeElement)el.blur()
}
knobKeys.onchange=()=>{
 document.querySelectorAll('#master,#knobs .dial').forEach(configureKnob);
 persist({knobKeys:knobKeys.checked})
};
function dragValue(drag,e,pixelsPerStep){
 // Apply Shift only to new movement and keep fractional steps between events.
 drag.value=Math.max(0,Math.min(100,drag.value+(drag.y-e.clientY)/(e.shiftKey?7:pixelsPerStep)));
 drag.y=e.clientY;
 return Math.round(drag.value)
}
function dialFace(){
 return '<svg viewBox="0 0 110 110" fill="none" aria-hidden="true">'+
 Array.from({length:21},(_,i)=>'<path d="M55 5v'+(i%5===0?5:3)+'" stroke="#838a92" stroke-width="1.2" transform="rotate('+(-135+i*13.5)+' 55 55)"/>').join('')+
 '<g stroke-width="3.4" stroke-linecap="round" transform="rotate(135 55 55)"><circle cx="55" cy="55" r="41" stroke="#3d4148" pathLength="400" stroke-dasharray="300 400"/><circle class="arc" cx="55" cy="55" r="41" stroke="var(--accent)" pathLength="400"/></g></svg><span class="cap"><span class="needle"></span></span>';
}
// Mighty Air estimates at 25-point intervals from Mightier Amp's TempoFormatter.
const delayMs=[79.727891,161.247,503.129,739.841,1197.279];
function delayTap(field,update){
 const tap=make('button','tapTempo','Tap');
 tap.type='button';
 tap.disabled=locked();
 tap.title='Tap twice in rhythm to set delay time (approx. 50–753 BPM).';
 tap.setAttribute('aria-label','Tap tempo');
 field.append(tap);
 let last=null,timer;
 tap.onclick=()=>{
  const now=performance.now(),ms=now-last;
  clearTimeout(timer);
  if(last===null||ms>1800){
   last=now;
   tap.textContent='Again';
   timer=setTimeout(()=>{last=null;tap.textContent='Tap'},1800);
   return
  }
  last=now;
  tap.textContent='Tap';
  update(delayCode(ms))
 }
}
function delayCode(ms){
 const i=delayMs.findIndex(t=>ms<=t);
 return i<0?100:i===0?0:25*(i-1+(ms-delayMs[i-1])/(delayMs[i]-delayMs[i-1]))
}
function delayTime(value){
 const i=Math.min(3,Math.floor(value/25));
 return delayMs[i]+(delayMs[i+1]-delayMs[i])*(value/25-i)
}
function knob(p){
 const host=make('div','control'),dial=make('div','dial'),input=make('input'),label=make('label','',p.name),extra=make('div','extra');
 const k=p.offset,high=100,val=()=>data()[k];
 const stepValue=delta=>val()+delta;
 label.htmlFor=input.id='param'+k;input.type='number';input.min=0;input.max=high;input.step=1;
 dial.setAttribute('role','slider');dial.setAttribute('aria-label',p.name+' knob');dial.setAttribute('aria-valuemin','0');dial.setAttribute('aria-valuemax',input.max);
 dial.setAttribute('aria-disabled',String(locked()));input.disabled=locked();
 configureKnob(dial);
 dial.title=knobHint+' Double-click to reset.';
 dial.innerHTML=dialFace();
 const field=make('div','knobField');
 field.append(input);
 const isTime=k===28;
 if(isTime){
  delayTap(field,update);
  label.textContent='Time (BPM)';
  input.min='50.11';input.max='752.56';input.step='0.01';
  input.style.width='78px'
 }
 const db=k===20?make('output','irDb'):null;
 if(db){
  db.htmlFor.add(input.id);
  field.append(db)
 }
 host.append(label,dial,field,extra);$('knobs').append(host);
 function paint(){
  const v=val(),fraction=Math.min(v/100,1);
  dial.style.setProperty('--rot',(-135+270*fraction)+'deg');dial.querySelector('.arc').setAttribute('stroke-dasharray',(300*fraction)+' 400');
  dial.setAttribute('aria-valuenow',v);input.value=v;host.classList.toggle('moved',v!==base[k]);
  if(isTime){
   const ms=delayTime(v);
   input.value=delayBpm(v);
   input.title='≈ '+Math.round(ms)+' ms · nearest preset step';
   dial.setAttribute('aria-valuetext',input.value+' BPM')
  }
  if(db)db.textContent=((v-50)*.12).toFixed(1)+' dB';
 }
 function update(v,record=true){
  if(locked()||!Number.isFinite(v))return;
  const before=draft.slice();
  draft[k]=Math.max(0,Math.min(high,Math.round(v)));
  if(record)remember(before);paint();status();
  if(before[k]!==draft[k]){
   live?.knobChanged(!!drag);
   live?.send();
   QR()
  }
 }
 input.onchange=()=>{if(input.value===''||(isTime&&input.valueAsNumber<=0))paint();else update(isTime?delayCode(60000/input.valueAsNumber):input.valueAsNumber)};
 input.onkeydown=e=>{if(e.key==='Enter')input.blur();if(e.key==='Escape'){paint();input.blur()}};
 input.addEventListener('ampknob',paint);
 let drag;
 dial.onpointerdown=e=>{
  if(locked()||e.button!==0||drag)return;
  e.preventDefault();
  if(knobKeys.checked)dial.focus({preventScroll:true});
  input.dataset.dragging='true';
  dial.setPointerCapture(e.pointerId);drag={y:e.clientY,value:val(),d:draft.slice(),id:e.pointerId}
 };
 dial.onpointermove=e=>{if(drag&&e.pointerId===drag.id)update(dragValue(drag,e,1.45),false)};
 dial.onlostpointercapture=()=>{if(drag){delete input.dataset.dragging;remember(drag.d);drag=null;live?.finishKnob();status()}};
 dial.ondblclick=()=>update(bytes(card.qr)[k]);
 dial.onwheel=e=>{if(locked())return;e.preventDefault();update(stepValue(-Math.sign(e.deltaY)*(e.shiftKey?1:2)))};
 dial.onkeydown=e=>{
  if(!knobKeys.checked)return;
  const step=e.shiftKey?5:1,target={ArrowUp:stepValue(step),ArrowRight:stepValue(step),ArrowDown:stepValue(-step),ArrowLeft:stepValue(-step),Home:0,End:high};
  if(Object.hasOwn(target,e.key)){e.preventDefault();update(target[e.key])}
 };
 paint()
}
function favorite(c){
 if(stars.has(c.slug))stars.delete(c.slug);else stars.add(c.slug);
 persist({favorites:[...stars]})
 pressed($('star'),stars.has(displayed().slug));if($('drawer').open)list()
}
$('star').onclick=()=>favorite(displayed());
function libraryOrder(items){
 // Compare only exposed controls. Unused bytes and switch encodings vary between QR sources.
 const signature=c=>{
  const raw=bytes(c.qr);
  return JSON.stringify(slots.map(s=>{
   const m=model(s,raw);
   return [on(s,raw),m.name,...m.controls.map(p=>raw[p.offset])]
  }))
 };
 const snapshots=items.filter(c=>c.mightyAir);
 const saved=items.filter(c=>c.saved&&!c.converted&&!c.adapted);
 const converted=items.filter(c=>c.converted);
 const adapted=items.filter(c=>c.adapted);
 const catalog=items.filter(c=>{
  if(c.saved||c.mightyAir)return false;
  const number=/^default-preset-([1-7])$/.exec(c.slug)?.[1];
  const channel=number&&snapshots.find(s=>s.channel===Number(number));
  return !channel||signature(c)!==signature(channel)
 });
 const sort=new Intl.Collator('en',{numeric:true,sensitivity:'base'});
 catalog.sort((a,b)=>sort.compare(a.title,b.title)||Number(a.variant)-Number(b.variant)||sort.compare(a.slug,b.slug));
 converted.sort((a,b)=>sort.compare(a.title,b.title));
 adapted.sort((a,b)=>sort.compare(a.title,b.title));
 return [...saved,...converted,...adapted,...catalog,...snapshots.sort((a,b)=>a.channel-b.channel)]
}
let trash=[], trashRevision, moving=false;
function updateLibrary(lib){
 trash=lib.trash||[];
 trashRevision=lib.trashRevision;
 // Keep the original snapshot set for duplicate detection even when a channel is in Trash.
 cards=libraryOrder([...lib.cards,...trash]).filter(c=>!trash.includes(c));
 $('count').textContent=cards.length
}
async function changeLibrary(action,c){
 if(moving)return;
 moving=true;
 $('clean').disabled=true;
 const error=$('libraryError');
 error.hidden=true;
 try{
  const lib=await api(action,action==='clean'?{trashRevision,confirm:true}:{slug:c.slug,qr:c.qr});
  if(action==='clean'){
   for(const item of trash)stars.delete(item.slug);
   persist({favorites:[...stars]})
   $('query').value=''
  }
  updateLibrary(lib);
  if(action==='trash'&&card.slug===c.slug){
   const url=new URL(location.href);url.search='';history.replaceState(null,'',url)
  }
  status();list()
 }catch(e){error.textContent=e.message;error.hidden=false}
 finally{moving=false;$('clean').disabled=!trash.length||!trashRevision}
}
$('clean').onclick=()=>{
 if(moving||!trash.length||!trashRevision)return;
 $('cleanSummary').textContent='Delete '+trash.length+(trash.length===1?' preset':' presets')+
  ' from Trash, including any hidden by search? This cannot be undone.';
 $('cleanConfirm').showModal()
};
$('cleanAll').onclick=()=>{$('cleanConfirm').close();changeLibrary('clean')};
function askTrash(c){
 $('trashName').textContent=c.title+' · '+metadata(c);
 $('moveTrash').onclick=()=>{$('trashConfirm').close();changeLibrary('trash',c)};
 $('trashConfirm').showModal()
}
const librarySort=$('librarySort'), sortKey='mightyMaster.librarySort';
const titleOrder=new Intl.Collator('en',{sensitivity:'base',numeric:true});
try{
 if((localStorage.getItem(sortKey)??localStorage.getItem('mightyMaster.savedSort'))==='az')librarySort.value='az'
}catch{}
librarySort.onchange=()=>{
 try{localStorage.setItem(sortKey,librarySort.value)}catch{}
 list()
};
function list(){
 $('filters').querySelector('[data-tab="trash"]').hidden=pickingBase;
 if(pickingBase&&tab==='trash')tab='all';
 $('clean').hidden=tab!=='trash';
 $('clean').disabled=moving||!trash.length||!trashRevision;
 $('sortHint').textContent=tab==='trash'?'Restore a preset to its original collection.':
  tab==='converted'?'Experimental Air presets':tab==='adapted'?'Replacement amp or cabinet':'';
 const words=$('query').value.toLowerCase().trim().split(/\s+/);
 $('filters').querySelectorAll('button').forEach(b=>pressed(b,b.dataset.tab===tab));
 const results=$('results');results.replaceChildren();
 const visible=[...(tab==='trash'?trash:cards)];
 if(librarySort.value==='az')visible.sort((a,b)=>titleOrder.compare(a.title,b.title));
 else{
  // Keep undated catalog entries and channel snapshots in their original order.
  const created=c=>Date.parse(c.created)||0;
  visible.sort((a,b)=>created(b)-created(a))
 }
 for(const c of visible){
  if(tab==='stars'&&!stars.has(c.slug)||tab==='saved'&&(!c.saved||c.converted||c.adapted)||
     tab==='converted'&&!c.converted||tab==='adapted'&&!c.adapted||tab==='air'&&!c.mightyAir)continue;
  const raw=bytes(c.qr);
  if(pickingBase&&(raw[1]!==2||c.qr===card.qr))continue;
  const names=slots.map(s=>model(s,raw).name);
  const hay=[c.title,c.slug,metadata(c),...names,...(c.aliases||[])].join(' ').toLowerCase();
  if(!words.every(w=>hay.includes(w)))continue;
  const row=make('div','item');
  if(tab==='trash'){
   const info=make('div','trashInfo',c.title),restore=make('button','restore','Restore');
   info.append(make('small','',metadata(c)+' · '+names[2]));
   restore.setAttribute('aria-label','Restore '+c.title);
   restore.onclick=()=>changeLibrary('restore',c);
   row.append(info,restore);results.append(row);continue
  }
  const button=make('button',card.slug===c.slug?'selected':'',c.title);
  button.append(make('small','',metadata(c)+' · '+names[2]+(c.aliases?.length?' · Also listed as '+c.aliases.join(', '):'')));
  button.onclick=()=>{
   $('drawer').close();
   if(pickingBase)choose(card,c);
   else if(c.slug!==card.slug||comparison)confirmChange(()=>choose(c))
  };
  const star=make('button',stars.has(c.slug)?'plain fav':'plain');star.setAttribute('aria-label','Favorite '+c.title);
  star.innerHTML=icon('star');star.onclick=()=>favorite(c);pressed(star,stars.has(c.slug));row.append(button,star);results.append(row)
  if(!pickingBase){
   const remove=make('button','plain remove');
   remove.innerHTML=icon('trash');remove.title='Move to Trash';
   remove.setAttribute('aria-label','Move '+c.title+' to Trash');
   remove.onclick=()=>askTrash(c);row.append(remove)
  }
 }
 if(!results.children.length)results.append(make('p','',tab==='trash'&&!trash.length?'Trash is empty.':tab==='saved'?'No matching presets. Use Save as to add one.':'No matches. Try another search.'))
}
$('drawer').onclose=()=>{pickingBase=false;$('drawer').querySelector('h3').textContent='Preset library'};
const recoveryKey='guitarTone.pendingSave.v1';
function recoveryOption(){
 const button=$('recoverDraft');
 button.hidden=true;
 if(pickingBase)return;
 try{
  const saved=JSON.parse(sessionStorage.getItem(recoveryKey));
  if(!saved?.qr||!saved.title)return;
  const raw=bytes(saved.qr);
  if(raw.length!==42||raw[1]!==2||!slots.every(s=>model(s,raw)))return;
  button.textContent='Recover draft · '+saved.title;
  button.onclick=()=>{
   $('drawer').close();
   confirmChange(()=>choose({title:saved.title,qr:saved.qr,artist:saved.artist,slug:'recovered',
    imported:true,author:'Recovered draft'}))
  };
  button.hidden=false
 }catch{}
}
$('library').onclick=()=>{if(!card)return;recoveryOption();$('drawer').showModal();$('query').value='';list();$('query').focus()};
$('filters').onclick=e=>{if(e.target.dataset.tab){tab=e.target.dataset.tab;list()}};
$('query').oninput=list;
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
$('save').onclick=()=>{
 if(locked())return;
 $('commit').lastChild.textContent=card.imported&&card.adapted?'Save to Adapted':
  card.imported&&card.converted?'Save to Converted':'Save to My presets';
 $('saveerror').textContent='';$('name').value=(card.title+' · '+(card.variant?'Variant':'Edit')).slice(0,80);
 $('section').value=presetSection(card);$('output').value=card.output||'Any';
 $('savebox').showModal();$('name').select()
};
// Sandboxed chat windows can run scripts but cannot submit native forms.
$('commit').onclick=e=>{
 e.preventDefault();
 if($('copy').reportValidity())$('copy').dispatchEvent(new Event('submit',{cancelable:true}))
};
$('copy').onsubmit=async e=>{
 e.preventDefault();if(busy||locked())return;busy=true;$('commit').disabled=true;
 try{
  const saved=await api('save',{qr:encode(draft),title:$('name').value,artist:card.artist,section:$('section').value,output:$('output').value,
   converted:!!(card.imported&&card.converted),adapted:!!(card.imported&&card.adapted)});
  cards=libraryOrder([saved,...cards]);$('savebox').close();busy=false;choose(saved);notify('Saved to '+saved.author)
 }catch(e){$('saveerror').textContent=e.message}finally{busy=false;$('commit').disabled=false}
};
$('savebox').oncancel=e=>{if(busy)e.preventDefault()};
function reviewConversion(initial,title){
 const dialog=$('conversion'),open=$('useConversion'),fields=$('replacements');
 let revision=0;
 $('sourceChain').textContent=initial.chain.join(' → ');
 $('conversionWarnings').replaceChildren(...initial.warnings.map(t=>make('li','',t)));
 $('conversionChanges').hidden=!initial.warnings.length;
 function preview(plan,message){
  open.disabled=!plan?.qr;
  $('targetChain').textContent=plan?.target.join(' → ')||message;
  $('conversionLevel').textContent=plan?'Level '+plan.level:'';
  open.onclick=()=>{
   if(!plan?.qr)return;
   dialog.close();
   const found=cards.find(c=>c.qr===plan.qr&&(c.converted||c.adapted));
   const adapted=Object.keys(plan.required).length>0;
   const prefix=adapted?'[Adapted] ':'[Converted] ';
   confirmChange(()=>choose(found||{title:prefix+title.replace(/^\[(Converted|Adapted)\]\s*/i,''),
    qr:plan.qr,slug:'import',imported:true,converted:!adapted,adapted,author:'Plug Pro / Space'}))
  }
 }
 async function refresh(){
  const request=++revision,choices={};
  for(const field of fields.querySelectorAll('select')){
   if(field.value===''){preview(null,'Choose a replacement for each missing block.');return}
   choices[field.name]=Number(field.value)
  }
  preview(null,'Updating preview…');
  try{
   const result=await api('convert',{source:initial.source,choices});
   if(request===revision&&dialog.open)preview(result.conversion)
  }catch(e){if(request===revision&&dialog.open)preview(null,e.message)}
 }
 fields.replaceChildren();
 for(const [key,description] of Object.entries(initial.required)){
  const label=make('label','',description),select=make('select');
  select.name=key;
  select.append(new Option(key==='amp'?'Choose Air amp…':'Choose Air cabinet…',''));
  slots[key==='amp'?2:3].models.forEach((m,i)=>select.append(new Option(m.name,i)));
  select.onchange=refresh;label.append(select);
  const field=make('div','replacement');
  field.append(label);
  const trial=initial.suggestions?.[key];
  if(trial){
   const apply=make('button','tryModel','Try '+trial.name);
   apply.type='button';
   apply.onclick=()=>{select.value=String(trial.index);refresh()};
   field.append(apply,make('small','',trial.note))
  }
  fields.append(field)
 }
 dialog.onclose=()=>{revision++};
 preview(initial.qr?initial:null,'Choose a replacement for each missing block.');
 dialog.showModal()
}
let importing=false;
async function load(file){
 if(!file||!card||busy||importing||document.querySelector('dialog[open]'))return;
 importing=true;$('import').disabled=true;
 try{
  const result=await api('import',file);
  if(busy||document.querySelector('dialog[open]'))return;
  const title=file.name.replace(/\.[^.]+$/,'')||'Imported preset';
  if(result.conversion){reviewConversion(result.conversion,title);return}
  const found=cards.find(c=>c.qr===result.qr);
  const open=()=>confirmChange(()=>choose(found||{
   title,qr:result.qr,slug:'import',imported:true,author:'Mightier Amp',converted:!!result.earlySource
  }));
  if(!result.earlySource){open();return}
  const dialog=$('earlyImport');
  $('earlyLevel').textContent='Amp Level '+result.level;
  $('openEarly').onclick=()=>{dialog.close();open()};
  dialog.showModal()
 }catch(e){notify(e.message)}finally{importing=false;$('import').disabled=false}
}
$('import').onclick=()=>$('file').click();
$('file').onchange=()=>{load($('file').files[0]);$('file').value=''};
window.addEventListener('dragover',e=>e.preventDefault());
window.addEventListener('drop',e=>{e.preventDefault();load(e.dataTransfer.files[0])});
window.addEventListener('paste',e=>{if(e.clipboardData.files.length)load(e.clipboardData.files[0])});
window.addEventListener('beforeunload',e=>{if(unsaved()){e.preventDefault();e.returnValue=''}});
window.addEventListener('keydown',e=>{
 if(!card||document.querySelector('dialog[open]')||['INPUT','SELECT'].includes(e.target.tagName))return;
 if(e.ctrlKey||e.metaKey){
  const k=e.key.toLowerCase();
  if(['z','y','s'].includes(k)){e.preventDefault();$(k==='s'?'save':k==='y'||e.shiftKey?'redo':'undo').click()}
 }
});
async function start(autoConnect){
 const lib=await api('library');slots=lib.slots;updateLibrary(lib);
 Gear.init().catch(()=>{$('gearOpen').textContent='Guide unavailable'});
 const params=new URLSearchParams(location.search);
 const preferred=startupMode==='specific'?startupPreset:startupMode==='last'?lastPreset:'';
 const ref=params.get('ref')||cards.find(c=>c.slug===preferred)?.slug||channelOne()?.slug||'default-preset-1';
 const action=params.get('action');
 let initial=cards.find(c=>c.slug===ref);
 if(!initial&&!params.has('ref')&&cards.length)initial=cards[0];
 if(!initial&&trash.some(c=>c.slug===ref))initial=cards[0]||{...trash[0],imported:true};
 if(!initial){
  try{initial=await api('ref',{ref})}
  catch{notify('Unknown reference.');initial=channelOne()||{...trash[0],imported:true}}
 }
 const valid=initial.slug===ref&&params.has('ref')&&bytes(initial.qr)[1]===2;
 if(valid&&action==='compare'){
  const source=ref.split('~')[0];
  const original=cards.find(c=>c.slug===source);
  if(original&&original.qr!==initial.qr){choose(initial,original);return}
  choose(initial);pickingBase=true;
  $('drawer').querySelector('h3').textContent='Choose A to compare with '+initial.title+' (B)';
  $('library').click();return
 }
 choose(initial);
 // Only a standalone launch may take over the amp. Preserve explicit preset links.
 if(autoConnect&&live&&!params.has('ref')&&!params.has('action'))live.autoStart();
 if(valid&&action==='save'){
  const output=params.get('output');
  if(output==='hd650'||output==='speakers')card={...card,output:output==='hd650'?'HD 650':'Speakers'};
  $('save').click()
 }
}
let live;

// Session master scales outgoing AMP Level independently of the QR draft.
function liveControl(settings){
 const panel=$('live'), connect=$('connect'), state=$('connection');
 const arm=$('arm'), enableHint=arm.title, delivery=$('delivery'), read=$('readAmp');
 if(location.origin!==document.querySelector('meta[name="editor-origin"]')?.content||document.querySelector('meta[name="tone-session"]')){
  panel.hidden=true;return
 }
 let socket=null, preset=null, armed=false, flight=null, samples=[], timer=null;
 const startupAmp=$('startupAmpChannel');
 startupAmp.value=String(settings.startupAmpChannel??1);
 startupAmp.onchange=()=>persist({startupAmpChannel:Number(startupAmp.value)});
 const keepPreset=$('keepPresetOnConnect');
 keepPreset.checked=settings.keepPresetOnConnect===true;
 keepPreset.onchange=()=>{
  startupControls();
  persist({keepPresetOnConnect:keepPreset.checked})
 };
 const autoConnect=$('autoConnect');
 autoConnect.checked=settings.autoConnect===true;
 autoConnect.onchange=()=>{
  startupControls();
  persist({autoConnect:autoConnect.checked})
 };
 const syncKnobs=$('syncKnobs');
 syncKnobs.checked=settings.syncKnobs;
 let knobRevision, lastTurn=null;
 function setKnobSync(){
  if(knobRevision!==undefined&&socket?.readyState===WebSocket.OPEN)
   socket.send(JSON.stringify({syncKnobs:syncKnobs.checked}))
 }
 syncKnobs.onchange=()=>{
  lastTurn=null;
  setKnobSync();
  persist({syncKnobs:syncKnobs.checked})
 };
 const port=$('serverPort'), savePort=$('savePort'), portHelp=$('portHelp');
 port.value=settings.serverPort??8769;
 const current='Current port '+location.port+'. ';
 portHelp.textContent=current+'Changes apply after restart.';
 savePort.onclick=async()=>{
  if(!port.reportValidity())return;
  savePort.disabled=port.disabled=true;
  try{
   const saved=await api('settings',{update:{serverPort:port.valueAsNumber}});
   portHelp.textContent=current+'Saved '+saved.serverPort+' for next launch.'
  }catch(e){portHelp.textContent=current+'Port not saved. '+e.message}
  finally{savePort.disabled=port.disabled=false}
 };
 const showTiming=$('showTiming');
 $('openSettings').hidden=false;
 $('openSettings').onclick=()=>{startupControls();$('settings').showModal()};
 showTiming.checked=settings.showTiming;
 function resetTiming(){
  samples=[];
  $('timing').hidden=true;
  $('timing').classList.toggle('enabled',showTiming.checked);
 }
 resetTiming();
 showTiming.onchange=()=>{
  resetTiming();
  persist({showTiming:showTiming.checked})
 };
 let pending=null, acknowledged=null;
 let audition=null, linked=null, ticket=null, operation='';
 const master=$('master');
 const masterDial=$('masterDial');
 masterDial.insertAdjacentHTML('afterbegin',dialFace());
 const masterArc=masterDial.querySelector('.arc');
 let confirmed=null, masterFlight=null;
 const limit=$('limitMaster');
 limit.checked=settings.limitMaster??true;
 limit.onchange=()=>persist({limitMaster:limit.checked});
 master.value=Math.min(limit.checked?25:100,settings.master??25);
 function paintMaster(){
  const percent=master.valueAsNumber;
  $('masterValue').value=percent+'%';
  master.setAttribute('aria-valuetext',percent+' percent');
  masterDial.style.setProperty('--rot',(-135+percent*2.7)+'deg');
  masterArc.setAttribute('stroke-dasharray',(percent*3)+' 400');
  masterDial.closest('.masterRow').classList.toggle('high',percent>25);
 }
 function updateMaster(){
  const value=master.valueAsNumber;
  if(socket&&preset&&masterFlight===null&&confirmed!==value&&socket.readyState===WebSocket.OPEN){
   masterFlight=value;
   socket.send(JSON.stringify({master:masterFlight}));
  }
  progress()
 }
 master.oninput=()=>{
  persist({master:master.valueAsNumber})
  updateMaster()
 };
 configureKnob(master);
 master.labels[0].onclick=e=>{if(!knobKeys.checked)e.preventDefault()};
 master.onkeydown=e=>{
  if(!knobKeys.checked&&/^(Arrow(Up|Down|Left|Right)|Home|End|PageUp|PageDown)$/.test(e.key))e.preventDefault()
 };
 // Never jump to an absolute volume on click.
 let masterDrag=null;
 master.onpointerdown=e=>{
  if(!e.isPrimary||e.button!==0||masterDrag)return;
  e.preventDefault();
  if(knobKeys.checked)master.focus({preventScroll:true});
  master.setPointerCapture(e.pointerId);
  masterDrag={id:e.pointerId,y:e.clientY,value:master.valueAsNumber};
 };
 master.onpointermove=e=>{
  if(masterDrag?.id!==e.pointerId)return;
  const value=dragValue(masterDrag,e,2);
  if(value!==master.valueAsNumber){master.value=value;master.dispatchEvent(new Event('input',{bubbles:true}))}
 };
 master.onlostpointercapture=()=>{masterDrag=null};
 for(const target of [master,$('masterValue'),master.labels[0]]){
  target.title=knobHint;
  target.addEventListener('wheel',e=>{
   if(e.ctrlKey||e.metaKey||!e.deltaY||master.disabled)return;
   e.preventDefault();
   const previous=master.valueAsNumber;
   master.value=previous-Math.sign(e.deltaY);
   if(master.valueAsNumber!==previous)master.dispatchEvent(new Event('input',{bubbles:true}))
  },{passive:false})
 }
 paintMaster();
 const wait=$('ampWait'), confirmAmp=$('ampConfirm');
 const eligible=()=>preset&&card&&data()[1]===2&&(audition?linked===card:card.snapshot===preset);
 function sync(){
  clearTimeout(settleTimer);adjusting=false;
  const ok=!!eligible();
  if(!ok){armed=false;pending=null;clearTimeout(timer);timer=null}
  pressed(arm,armed);
  arm.classList.toggle('primary',!armed);
  arm.title=armed?'Stop sending edits to the amp. The current sound stays active.':enableHint;
  arm.textContent=armed?'Disable Live Control':'Enable Live Control';
  $('knobs').classList.toggle('onAir',armed);
  $('chain').classList.toggle('onAir',armed);
  $('model').disabled=locked()||slots[block].model===null;
  progress()
 }
 let sendingTimer=null;
 // A passing match during a drag or wheel burst is not a settled draft.
 let adjusting=false, settleTimer=null;
 function finishKnob(){
  clearTimeout(settleTimer);
  if(adjusting){adjusting=false;progress()}
 }
 function knobChanged(dragging){
  if(armed||!preset)return;
  adjusting=true;
  clearTimeout(settleTimer);
  if(!dragging)settleTimer=setTimeout(finishKnob,180)
 }
 let deliveredDraft=null;
 function showDelivery(text,compact=false){
  deliveredDraft=text&&draft?draft.slice():null;
  delivery.classList.toggle('compact',compact);
  delivery.title=text;
  delivery.textContent=text;
 }
 function progress(){
  paintMaster();
  const editing=!!pending||!!flight;
  const sendingMaster=masterFlight!==null;
  const sendingChanges=editing||sendingMaster;
  function setAvailability(button,allowed,waiting=allowed){
   // Keep MIDI interlocks without dimming controls during each knob step.
   button.classList.toggle('waitingForReply',waiting&&sendingChanges);
   button.disabled=!allowed||sendingChanges;
  }
  if(deliveredDraft&&(!draft||!same(deliveredDraft,draft)||viewA))showDelivery('');
  const aligned=!adjusting&&eligible()&&acknowledged&&same(acknowledged,draft);
  if(armed)arm.disabled=false;
  else setAvailability(arm,aligned&&!viewA);
  $('armHint').textContent=!preset||armed?'':
   viewA?'Select B to enable Live Control.':aligned?'':
   eligible()?'Send this draft to match the amp, or restore the saved channel.':
   'Send this draft or read the current channel to enable Live Control.';
  $('armHint').hidden=!$('armHint').textContent;
  const ready=!!card&&!busy&&!operation&&!viewA&&draft[1]===2;
  $('sendAmp').hidden=$('saveAmp').hidden=!preset;
  $('saveAmp').title=viewA?'Switch to B to save the current preset.':
   !audition?'Use Send to Amp first, then choose a channel to overwrite.':
   !same(audition,draft)?'Send your latest changes to the amp before saving.':
   'Choose an amp channel and confirm to overwrite it with the current preset.';
  setAvailability($('sendAmp'),ready&&!!preset);
  setAvailability($('restoreAmp'),!!preset&&!operation&&!busy);
  const canSave=!adjusting&&ready&&!!preset&&!!audition&&same(audition,draft);
  setAvailability($('saveAmp'),canSave,canSave||(ready&&armed&&editing&&!!audition));
  $('transferHint').textContent=!preset?'':viewA?'Select B to send edits.':card&&draft[1]!==2?'Early preset · read only':'';
  setAvailability(read,!!preset);
  for(const button of $('channelPicker').children)setAvailability(button,!!preset&&!busy&&!operation);
  const sending=$('sending');
  sending.parentElement.setAttribute('aria-busy',String(sendingChanges));
  if(!sendingChanges){
   clearTimeout(sendingTimer);sendingTimer=null;
   sending.hidden=true;sending.textContent='';
  }else if(sendingTimer===null){
   sendingTimer=setTimeout(()=>{
    sending.hidden=false;sending.textContent='Sending changes…'
   },1000)
  }
 }
 function disable(){
  armed=false;pending=null;clearTimeout(timer);timer=null;
  if(card){sync();status()}
 }
 function stop(reason){
  if(disconnectTimer!==null){
   clearTimeout(disconnectTimer);disconnectTimer=null;
   if(reason!=='Disconnected')reason+=' Drum stop unconfirmed. Check the amp.'
  }
  drumSupported=false;stopPending=false;connect.disabled=false;
  for(const input of Object.values(drumInputs))input.disabled=true;
  drumToggle.disabled=true;
  $('drumStatus').hidden=true;
  clearTimeout(previewTimer);previewFlight=null;channelCache.clear();
  resetDrumEdits();
  if(operation==='Saving channel…'&&reason.startsWith('Connection closed'))reason+=' Save and volume uncertain. Keep the guitar muted and check the amp.';
  if(operation.startsWith('Switching amp')&&reason.startsWith('Connection closed'))reason+=' Channel and volume uncertain. Mute the guitar and check the amp.';
  finish();audition=linked=null;
  confirmed=masterFlight=null;knobRevision=undefined;lastTurn=null;
  const old=socket;socket=null;flight=null;preset=null;disable();old?.close();
  showInactiveChannels();
  connect.classList.add('primary');connect.textContent='Connect';state.textContent=reason;
  $('ampUsb').hidden=true;
  $('ampFirmware').textContent=$('ampBattery').textContent=''
 }
 function flush(){
  timer=null;
  if(!armed||flight||masterFlight!==null||!pending||socket?.readyState!==WebSocket.OPEN)return;
  if(acknowledged&&same(pending.patch,acknowledged)){pending=null;progress();return}
  flight=pending;pending=null;
  socket.send(JSON.stringify({live:encode(flight.patch),knobRevision}))
 }
 function send(){
  if(!armed||!eligible())return;
  // Keep only the latest complete draft. The server diffs against the last
  // acknowledged state, including when models change while a write is in flight.
  pending={patch:data().slice(),start:showTiming.checked?performance.now():null};
  progress();
  if(!flight&&!timer)timer=setTimeout(flush,20)
 }
 function followKnobs(msg){
  if(!preset||msg.channel!==preset.channel||msg.knobRevision<=knobRevision)return;
  knobRevision=msg.knobRevision;
  if(ticket){
   finish();
   notify('Amp knobs changed. Review the preset before saving again.')
  }
  const before=draft.slice(), now=performance.now();
  const following=syncKnobs.checked&&eligible()&&!locked()&&!operation;
  const changed=[];
  for(const [key,value] of Object.entries(msg.knobs)){
   const k=Number(key), modelKey=k===34?32:k===30?27:11;
   const input=$('param'+k);
   const editing=input&&(input.dataset.dragging||input===document.activeElement&&input.valueAsNumber!==draft[k]);
   const apply=following&&draft[modelKey]===acknowledged[modelKey]&&!editing;
   acknowledged[k]=value;
   if(audition)audition[k]=value;
   if(!apply){
    // Keep unrelated drafts and the original A view intact.
    if(armed)disable();
    continue
   }
   if(pending)pending.patch[k]=value;
   if(draft[k]===value)continue;
   draft[k]=value;changed.push(k);
   input?.dispatchEvent(new Event('ampknob'))
  }
  if(!changed.length){progress();return}
  // Collapse a continuous turn into one undo step, but keep other edits separate.
  const keys=changed.join(',');
  if(!lastTurn||lastTurn.card!==card||lastTurn.keys!==keys||now-lastTurn.time>350||
     lastTurn.undo!==undo.at(-1)||!same(lastTurn.after,before))remember(before);
  lastTurn={card,keys,time:now,undo:undo.at(-1),after:draft.slice()};
  status();QR()
 }
 function reportTiming(msg){
  const elapsed=performance.now()-flight.start;
  samples.push(elapsed);if(samples.length>20)samples.shift();
  const sorted=samples.slice().sort((a,b)=>a-b), mid=Math.floor(sorted.length/2);
  const median=(sorted[mid]+sorted[Math.floor((sorted.length-1)/2)])/2;
  $('totalMs').textContent=Math.round(elapsed)+' ms';
  $('checkMs').textContent=msg.checkMs+' ms';$('writeMs').textContent=msg.writeMs+' ms';
  $('median').textContent='Median '+Math.round(median)+' ms · '+samples.length+' replies';
  $('timing').hidden=false;
 }
 function report(msg){
  if(!flight||msg.live!==encode(flight.patch)){
   stop('Unexpected reply. Reconnect to continue.');return
  }
  acknowledged=flight.patch;
  if(audition)audition=acknowledged;
  if(showTiming.checked&&flight.start!==null)reportTiming(msg);
  flight=null;sync();flush()
 }
 let countdownTimer, expiresAt;
 function updateCountdown(){
  const remaining=expiresAt-Date.now();
  const seconds=Math.ceil(remaining/1000);
  $('writeAmp').disabled=remaining<=0;
  $('ampCountdown').textContent=remaining>0
   ? 'Confirm within '+seconds+(seconds===1?' second.':' seconds.')
   : 'Confirmation expired. Cancel and reopen Save to Amp.';
  if(remaining>0)countdownTimer=setTimeout(updateCountdown,remaining-(seconds-1)*1000)
 }
 function finish(){
  clearTimeout(countdownTimer);
  operation='';ticket=null;wait.close();confirmAmp.close()
 }
 function transact(message,label){
  if(!socket||operation)return;
  operation=label;$('ampAction').textContent=label;wait.showModal();
  socket.send(JSON.stringify(message))
 }
 wait.oncancel=e=>e.preventDefault();
 $('sendAmp').onclick=()=>transact({send:encode(draft)},'Sending temporary sound…');
 $('restoreAmp').onclick=()=>transact({restore:true},'Restoring saved channel…');
 $('saveAmp').onclick=()=>transact({prepare:encode(draft),destination:preset.channel},'Checking preset…');
 confirmAmp.oncancel=$('cancelAmp').onclick=()=>{
  if(ticket)socket.send(JSON.stringify({cancel:true}));
  finish()
 };
 $('writeAmp').onclick=()=>{
  if(!ticket||Date.now()>=expiresAt)return;
  try{
   sessionStorage.setItem(recoveryKey,JSON.stringify({title:card.title,artist:card.artist,qr:encode(draft)}))
  }catch{notify('Draft recovery unavailable. Keep this tab open.')}
  const confirmation=ticket;finish();transact(confirmation,'Saving channel…')
 };
 // Mighty Air palette from Mightier Amp's PresetConstants.channelColorsAir (1–7).
 const channelColors=['#00ff00','#d4ca00','#ff0000','#ff00ffdc','#00bfff','#e08e00','#147dff'];
 let channelSelection=false;
 function pickChannel(number){
  if(!preset||operation||number===preset.channel)return;
  const source=preset;
  confirmChange(()=>{
   if(!socket||preset!==source||operation)return;
   disable();
   transact({recallChannel:number},'Switching amp to channel '+number+'…')
  })
 }
 function pickDestination(number){
  if(!ticket||number===Number($('savePicker').dataset.channel))return;
  finish();
  transact({prepare:encode(draft),destination:number},'Reading channel '+number+'…')
 }
 const channelCache=new Map();
 let canPreview=false, previewTimer=null, previewFlight=null;
 function channelMatch(saved){
  const actual=bytes(saved.qr);
  // Compare the same controls as transfer verification. Master may reduce stored AMP Level.
  let best=Infinity, names=new Set();
  for(const c of cards){
   if(/^NUX CH [1-7] · .* · .* UTC$/.test(c.title))continue;
   const source=bytes(c.qr);
   if(source[1]!==2||actual[13]>source[13]+1)continue;
   let score=actual[13]===source[13]?0:2;
   const matches=slots.every(s=>{
    const m=model(s,source);
    if(m!==model(s,actual)||on(s,source)!==on(s,actual))return false;
    return m.controls.every(p=>{
     const k=p.offset;
     if(k===13||source[k]===actual[k])return true;
     if(positionsByName[p.name]||Math.abs(source[k]-actual[k])>1)return false;
     score|=1;
     return true
    })
   });
   if(!matches||score>best)continue;
   if(score<best){best=score;names.clear()}
   names.add(c.toneName||c.title)
  }
  if(names.size===1)return {name:[...names][0],approximate:best!==0}
 }
 function channelTip(button,n){
  const original=cards.find(c=>c.mightyAir&&c.channel===n);
  const saved=channelCache.get(n)?.card;
  const source=saved||original;
  const match=channelCache.get(n)?.match;
  const name=saved?match?.name:original?.toneName;
  const heading='Channel '+n+(name?' · '+name:'');
  let detail='No channel data';
  if(source){
   const raw=bytes(source.qr);
   detail=(saved?'Amp':'Library copy')+' · '+model(slots[2],raw).name+' / '+model(slots[3],raw).name
  }
  button.dataset.tip=heading+'\n'+detail;
  button.setAttribute('aria-label',(button.closest('#savePicker')?'Save to ':'Switch to ')+heading+' · '+detail)
 }
 function rememberChannel(c){
  channelCache.set(c.channel,{card:c,match:channelMatch(c),time:Date.now()});
  for(const picker of [$('channelPicker'),$('savePicker')]){
   const button=picker.children[c.channel-1];
   if(button)channelTip(button,c.channel)
  }
 }
 function previewChannel(button,n){
  clearTimeout(previewTimer);
  previewTimer=setTimeout(()=>{
   if(!canPreview||previewFlight||operation||!button.isConnected||button.disabled||
      socket?.readyState!==WebSocket.OPEN||Date.now()-channelCache.get(n)?.time<10000)return;
   previewFlight=n;
   socket.send(JSON.stringify({previewChannel:n}))
  },250)
 }
 function paintPicker(id,selected,select){
  const picker=$(id);
  picker.dataset.channel=selected;
  picker.replaceChildren();
  channelColors.forEach((color,index)=>{
   const n=index+1, button=document.createElement('button');
   button.type='button';button.textContent=n;
   button.style.setProperty('--ch',color);
   button.onpointerenter=()=>previewChannel(button,n);
   button.onpointerleave=()=>clearTimeout(previewTimer);
   button.onfocus=()=>{if(button.matches(':focus-visible'))previewChannel(button,n)};
   button.onblur=()=>clearTimeout(previewTimer);
   pressed(button,n===selected);
   button.onclick=()=>select(n);
   picker.append(button);
   if(selected)channelTip(button,n)
  })
 }
 function showInactiveChannels(){
  panel.classList.remove('online');
  $('channelBar').hidden=false;
  paintPicker('channelPicker',0,pickChannel);
  for(const button of $('channelPicker').children)button.disabled=true;
  $('patch').style.removeProperty('--channel-color');
  $('patch').textContent='No channel selected';
  showDelivery('');
  resetTiming()
 }
 function showChannel(){
  rememberChannel(preset);
  $('channelBar').hidden=!channelSelection;
  if(channelSelection)paintPicker('channelPicker',preset.channel,pickChannel);
  $('patch').style.setProperty('--channel-color',channelColors[preset.channel-1]||'var(--dim)');
  $('patch').textContent='Amp channel '+preset.channel+' · '+preset.amp+' / '+preset.cab
 }
 arm.onclick=()=>{
  if(armed){disable();return}
  if(!eligible())return;
  armed=true;redraw(false)
 };
 function chooseChannel(snapshot){
  const match=channelCache.get(snapshot.channel)?.match;
  const channel='Mighty Air · Channel '+snapshot.channel;
  const source=!match?'Saved channel':match.approximate?'Likely library match':'Library match';
  const author=channel+' · '+source;
  choose({title:match?.name||channel,author,qr:snapshot.qr,
          slug:'amp',imported:true,liveCopy:true,snapshot})
 }
 function loadChannel(snapshot){
  if(busy||document.querySelector('dialog[open]')){
   notify('Channel read. Use Read current channel to load it after closing the dialog.');return
  }
  confirmChange(()=>{if(snapshot===preset)chooseChannel(snapshot)})
 }
 read.onclick=()=>{
  resetDrumEdits();
  audition=linked=preset=null;disable();showInactiveChannels();
  socket.send(JSON.stringify({read:true}))
 };
 const drumInputs={bpm:$('drumTempo'),level:$('drumLevel'),style:$('drumStyle')};
 let drumTimer=null, drumFlight=false, drumChanges={};
 function resetDrumEdits(){
  clearTimeout(drumTimer);drumTimer=null;drumChanges={};drumFlight=false
 }
 const drumToggle=$('drumToggle'), playbackKey='guitarTone.drumPlaying';
 let drumPlaying=false, drumSupported=false, stopPending=false, disconnectTimer=null;
 // No initial playback snapshot. Remember the last command or panel event.
 try{drumPlaying=sessionStorage.getItem(playbackKey)==='true'}catch{}
 function paintDrums(){
  drumToggle.textContent=drumPlaying?'Stop':'Start';
  drumToggle.classList.toggle('playing',drumPlaying);
  drumToggle.disabled=!drumSupported;
  drumToggle.removeAttribute('aria-busy')
 }
 function setPlayback(playing){
  drumPlaying=playing;
  try{sessionStorage.setItem(playbackKey,String(playing))}catch{}
  paintDrums()
 }
 function drumReady(){
  return socket?.readyState===WebSocket.OPEN&&preset&&!operation&&drumSupported
 }
 function flushDrums(){
  if(drumTimer!==null||drumFlight||!Object.keys(drumChanges).length||!drumReady())return;
  // Mighty Air resets tempo on pattern changes. Send BPM after the style CC.
  if('style' in drumChanges){
   if(!drumInputs.bpm.reportValidity())return;
   drumChanges.bpm=drumInputs.bpm.valueAsNumber
  }
  drumFlight=true;
  socket.send(JSON.stringify({drums:{action:'edit',...drumChanges}}));
  drumChanges={}
 }
 for(const [key,input] of Object.entries(drumInputs)){
  input.oninput=()=>{
   if(!drumReady())return;
   clearTimeout(drumTimer);drumTimer=null;
   if(!input.validity.valid)delete drumChanges[key];
   else drumChanges[key]=key==='style'?input.selectedIndex:input.valueAsNumber;
   // Allow typing a complete number. Native change events commit immediately.
   drumTimer=setTimeout(()=>{drumTimer=null;flushDrums()},200)
  };
  input.onchange=()=>{clearTimeout(drumTimer);drumTimer=null;flushDrums()}
  if(input.type!=='number')continue;
  const label=input.labels[0];
  label.title=key==='bpm'?'Scroll to adjust tempo by 1 BPM':'Scroll to adjust drum level by 1%';
  label.addEventListener('wheel',e=>{
   if(e.ctrlKey||e.metaKey||!e.deltaY||input.disabled||!drumReady())return;
   e.preventDefault();
   const previous=input.value;
   if(e.deltaY<0)input.stepUp();else input.stepDown();
   if(input.value===previous)return;
   input.dispatchEvent(new Event('input',{bubbles:true}));
   input.dispatchEvent(new Event('change',{bubbles:true}))
  },{passive:false})
 }
 drumToggle.onclick=()=>{
  if(!drumReady()||drumToggle.disabled)return;
  if(!drumPlaying&&(!drumInputs.bpm.reportValidity()||!drumInputs.level.reportValidity()))return;
  resetDrumEdits();
  drumToggle.disabled=true;
  drumToggle.setAttribute('aria-busy','true');
  const drums=drumPlaying?'stop':{action:'start',style:drumInputs.style.selectedIndex,
   bpm:drumInputs.bpm.valueAsNumber,level:drumInputs.level.valueAsNumber};
  stopPending=drums==='stop';
  socket.send(JSON.stringify({drums}))
 };
 function disconnect(){
  if(disconnectTimer!==null)return;
  if(!drumSupported){stop('Disconnected');return}
  // The amp has no playback readback. Stop even if this tab shows Start.
  resetDrumEdits();clearTimeout(previewTimer);disable();
  connect.disabled=true;connect.textContent='Disconnecting…';
  operation='Stopping drums…';$('ampAction').textContent=operation;wait.showModal();
  disconnectTimer=setTimeout(()=>stop('Disconnected.'),5000);
  if(socket.readyState!==WebSocket.OPEN){stop('Connection closed.');return}
  if(!stopPending)socket.send(JSON.stringify({drums:'stop'}))
 }
 connect.onclick=()=>openConnection(false);
 function openConnection(automatic){
  if(socket){disconnect();return}
  connect.classList.remove('primary');state.textContent='Disconnected';connect.textContent='Cancel';
  let keepInitial=keepPreset.checked;
  const target=automatic&&Number(startupAmp.value)?'&startupAmpChannel='+startupAmp.value:'';
  const ws=socket=new WebSocket('ws://'+location.host+'/live?master='+master.valueAsNumber+'&knobs='+(syncKnobs.checked?1:0)+target+'&battery=1&usb=1');
  // Read the remaining slots serially so user commands can run between reads.
  let remaining=null;
  function readNextChannel(){
   if(socket!==ws||disconnectTimer!==null||ws.readyState!==WebSocket.OPEN||!remaining?.length)return;
   if(previewFlight||operation||flight||masterFlight!==null||!preset){
    setTimeout(readNextChannel,80);return
   }
   const n=remaining.shift();
   if(channelCache.has(n)){readNextChannel();return}
   previewFlight=n;
   ws.send(JSON.stringify({previewChannel:n}))
  }
  ws.onclose=()=>{if(socket===ws)stop('Connection closed. Check Bluetooth and reconnect.')};
  ws.onmessage=e=>{
   if(socket!==ws)return;
   const msg=JSON.parse(e.data);
   if(disconnectTimer!==null&&!msg.error&&msg.drums!=='stop')return;
   if('ampUsb' in msg){$('ampUsb').hidden=msg.ampUsb!==true;return}
   if('batteryPercent' in msg){
    const battery=$('ampBattery'),value=msg.batteryPercent;
    battery.textContent=value===null?'':value+'%';
    battery.classList.toggle('low',value!==null&&value<=20);
    battery.classList.toggle('medium',value>20&&value<=40);
    battery.style.setProperty('--charge',battery.textContent);
    return
   }
   if(msg.knobs){followKnobs(msg);return}
   if(msg.staleLive){
    // An amp turn overtook a draft already on the wire. Re-diff only the latest edit.
    flight=null;pending=null;
    if(armed)send();
    progress();return
   }
   if(msg.saveRejected){
    finish();progress();showDelivery(msg.error);notify(msg.error);return
   }
   if(msg.error){stop(msg.error);return}
   if(msg.unchangedChannel){finish();progress();return}
   if(msg.previewChannel){
    previewFlight=null;
    if(msg.preview)rememberChannel(msg.preview);
    else{
     channelCache.delete(msg.previewChannel);
     for(const picker of [$('channelPicker'),$('savePicker')]){
      const button=picker.children[msg.previewChannel-1];
      if(button)channelTip(button,msg.previewChannel)
     }
    }
    readNextChannel();
    return
   }
   if(msg.drumPanel){
    if(!syncKnobs.checked||!drumSupported)return;
    const {style,playing}=msg.drumPanel;
    // Replace only pending edits for the same controls, without firing input events.
    if(Number.isInteger(style)&&style>=0&&style<drumInputs.style.options.length){
     delete drumChanges.style;
     drumInputs.style.selectedIndex=style
    }
    for(const key of ['level','bpm']){
     const value=msg.drumPanel[key],input=drumInputs[key];
     if(Number.isInteger(value)&&value>=Number(input.min)&&value<=Number(input.max)){
      delete drumChanges[key];
      input.value=value
     }
    }
    if(typeof playing==='boolean'&&!drumToggle.disabled)setPlayback(playing);
    return
   }
   if(msg.drums){
    const d=msg.drums;
    if(d.action==='edit'){
     drumFlight=false;flushDrums()
    }else if(d==='stop'||d.action==='start'){
     stopPending=false;
     setPlayback(d!=='stop');
     if(disconnectTimer!==null)stop('Disconnected')
    }
    return
   }
   if(msg.qr){
    knobRevision=msg.knobRevision;lastTurn=null;
    if(msg.syncKnobs!==syncKnobs.checked)setKnobSync();
    if(msg.channelSelection&&(!msg.channelMaster||!msg.physicalRecall)){
     stop('Restart the Mighty Master server before switching channels.');return
    }
    if(msg.switched)audition=linked=null;
    if(msg.externalChannel){
     if(flight||operation||masterFlight!==null){
      stop('Channel changed during a command. Check the amp and reconnect.');return
     }
     resetDrumEdits();audition=linked=null;
    }
    channelSelection=msg.channelSelection===true;
    canPreview=msg.channelPreview===true;
    const supported=msg.drumEdits===true;
    for(const input of Object.values(drumInputs))input.disabled=!supported;
    drumSupported=supported;
    paintDrums();
    $('drumStatus').hidden=supported;
    $('drumStatus').textContent=supported?'':
     'Restart the Mighty Master server to enable drum edits, then reconnect.';
   }
   if(!Number.isInteger(msg.master)){stop('Master volume unavailable. Restart the editor.');return}
   confirmed=msg.master;
   if('live' in msg){report(msg);return}
   if(masterFlight!==null&&msg.master===masterFlight&&!msg.qr){
    masterFlight=null;updateMaster();flush();return
   }
   finish();
   if(msg.ticket){
    if(!msg.originalLevelSave){notify('Restart the Mighty Master server before saving at original Level.');return}
    if(msg.previousQR)rememberChannel({channel:msg.channel,qr:msg.previousQR});
    const previous=msg.previousQR&&channelCache.get(msg.channel)?.match;
    ticket={confirmOriginal:msg.ticket};
    if(previous)ticket.previousName=(previous.approximate?'≈ ':'')+previous.name;
    $('savePicker').hidden=!channelSelection;
    if(channelSelection)paintPicker('savePicker',msg.channel,pickDestination);
    $('previousSound').textContent=msg.previousAmp?'Currently saved: '+
     (ticket.previousName?ticket.previousName+' · ':'')+msg.previousAmp+' / '+msg.previousCab:'';
    $('ampDestination').textContent='Overwrite NUX channel '+msg.channel+'?';
    $('ampDetails').textContent=card.title+' · '+msg.amp+' / '+msg.cab;
    expiresAt=msg.expiresAtMs??Date.now()+60000;
    updateCountdown();
    confirmAmp.showModal();$('cancelAmp').focus();return
   }
   if(msg.applied){
    acknowledged=msg.restored?bytes(msg.applied.qr):draft.slice();
    audition=msg.restored?null:draft.slice();linked=msg.restored?null:card;
    disable();showChannel();
    showDelivery(msg.restored?'Channel sound restored on the amp. Your edits are still in the editor.':
     'Temporary preset sent · '+card.title,true);
    return
   }
   if(msg.saved){
    try{sessionStorage.removeItem(recoveryKey)}catch{}
    preset=msg.saved;acknowledged=bytes(preset.qr);audition=linked=null;cards.unshift(msg.backup);
    disable();showChannel();
    $('count').textContent=cards.length;
    showDelivery('Channel '+preset.channel+' saved at Level '+bytes(preset.qr)[13]+
     '. Playback Master '+msg.master+'%. Previous sound in My presets.');return
   }
   preset=msg;acknowledged=bytes(msg.working||preset.qr);disable();panel.classList.add('online');
   state.textContent='Connected';
   $('ampFirmware').textContent=msg.firmwareVersion?'FW '+msg.firmwareVersion:'';
   connect.textContent='Disconnect';
   showChannel();updateMaster();
   resetTiming();
   showDelivery('');
   // Only the first snapshot belongs to Connect. Reads and switches stay explicit.
   if(!keepInitial){
    if(msg.switched)chooseChannel(preset);
    else loadChannel(preset);
   }
   keepInitial=false;
   if(canPreview&&remaining===null){
    remaining=channelColors.map((_,i)=>i+1).filter(n=>n!==preset.channel);
    readNextChannel()
   }
  }
 };
 showInactiveChannels();
 window.addEventListener('pagehide',()=>stop('Disconnected'));
 return {sync,disable,send,progress,knobChanged,finishKnob,armed:()=>armed,autoStart:()=>openConnection(true)}
}
async function initialize(){
 const seed=embedded?null:browserSettings();
 let settings;
 try{settings=await api('settings',{init:seed})}
 catch{settings=seed||{};notify('Could not load Data/settings.json. Check the file.')}
 startupMode=settings.startupMode||'default';
 startupPreset=settings.startupPreset||'';
 lastPreset=settings.lastPreset||'';
 stars=new Set(settings.favorites||[]);
 liveQR=settings.liveQR??true;
 $('qrLive').setAttribute('aria-checked',String(liveQR));
 knobKeys.checked=settings.knobKeys??false;
 live=liveControl({syncKnobs:true,showTiming:false,...settings});
 await start(!embedded&&settings.autoConnect===true)
}
initialize().catch(e=>{$('title').textContent='Could not load the library';notify(e.message)});
