import {file,input} from './inputs.js'
export const theme='media',title='Subtitle review',table='Timing and dialogue',columns=['Timecode','Review','Text'],start='Prepare a media track',intro='Upload audio or video for local transcription, or compare two subtitle tracks. Choose media first to clear the sample. Use a multilingual model for languages other than English.'
export function fields(root,d,change){
 let m=input(root,'Media · up to 250 MB','file','',()=>{})
 m.id='media';m.onchange=()=>{delete d.source;delete d.target;d.anchors=[];change()}
 file(root,'Source · SRT or WebVTT',d,'source',change)
 file(root,'Translation · SRT or WebVTT',d,'target',change)
 input(root,'Spoken language','text',d.language||'en',v=>{d.language=v;change()})
 input(root,'Translation language · optional','text',d.translation||'',v=>{d.translation=v;change()})
 input(root,'Target shift in ms','number',0,v=>{d.anchors=[[0,v/1000]];change()})
 input(root,'Compute rate per hour','number',d.rate_per_hour||0,v=>{d.rate_per_hour=v;change()})
 let diar=input(root,'Local speaker labels · optional model','checkbox','',()=>{d.diarize=diar.checked;change()});diar.checked=!!d.diarize
 let opt=input(root,'Compare dialogue in same language','checkbox','',()=>{d.same_language=opt.checked;change()});opt.checked=d.same_language!==false
}
export function stage(root,j,{el,button}){
 const r=j.result,end=Math.max(...[...r.source,...r.target].map(x=>x.end))
 let player
 if(r.has_media){player=el(root,'video');player.controls=true;player.src='/api/jobs/'+j.id+'/media';let sub=el(root,'b');player.ontimeupdate=()=>{sub.textContent=r.target.filter(c=>c.start<=player.currentTime&&player.currentTime<c.end).map(c=>c.text).join(' ')}}
 for(let k of ['source','target']){
  el(root,'small',k+' · '+r[k].length+' cues')
  let lane=el(root,'div','','lane '+k)
  for(let c of r[k]){
   let b=button(lane,c.text,()=>{if(player)player.currentTime=c.start;document.querySelector('#clock').textContent=c.start.toFixed(2)+'s · '+c.text})
   if(k==='target'&&r.rows.find(x=>x.id==='t'+r.target.indexOf(c))?.issue)b.className='alert';b.style.left=100*c.start/end+'%';b.style.width=100*(c.end-c.start)/end+'%';b.title=c.text
  }
 }
 if(r.processing_seconds)el(root,'small','Compute · '+r.processing_seconds+' s · estimated cost '+r.estimated_cost+' at your rate')
 el(root,'div','Select a block to locate its dialogue.').id='clock'
}
export function inspect(root,row,j,{el,button,save,write}){
 if(row.speaker)el(root,'b',row.speaker);if(row.speed)el(root,'small',row.speed+' characters / sec')
 if(row.id.startsWith('t')&&write()){
  let field=el(root,'textarea');field.value=row.text
  button(root,'Save revised track',async()=>{
   let target=structuredClone(j.result.target);target[Number(row.id.slice(1))].text=field.value
   let f=j.result.has_media?await (await fetch('/api/jobs/'+j.id+'/media')).blob():null
   await save({source:j.result.source,target,same_language:j.source.same_language&&!j.source.translation},f)
  })
 }
}
