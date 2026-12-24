const el=id=>document.getElementById(id)
const fmt=n=>Number(n).toLocaleString("en-GB",{maximumFractionDigits:2})
const safe=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const note=t=>el('message').textContent=t
async function fetchData(path, opts={}){
  const r=await fetch(path,opts)
  let data
  try {data=await r.json()} catch{throw Error('The studio is unavailable. Please try again.')}
  if (!r.ok) throw Error(data.error||'Network error')
  return data
}
function panel(title,caption,body){
  return '<div class="panel"><h3>'+title+'</h3><p>'+caption+'</p>'+body+'</div>'
}
function table(headers, rows){
  return '<table><thead><tr>'+headers.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+
    rows.map(row=>'<tr>'+row.map(x=>'<td>'+safe(x)+'</td>').join('')+'</tr>').join('')+'</tbody></table>'
}
function bars(data){
  const high=Math.max(...data.map(x=>x[1]))
  return data.map(([name,n])=>'<div class="bars"><span>'+safe(name)+'</span><i style="width:'+
    100*n/high+'%"></i><strong>'+fmt(n)+'</strong></div>').join('')||'No matching words.'
}
function desk(){
  let files=[],rows=[],active=0,limit,pace,seconds
  function refresh(){
    seconds=Number(el('slot').value)
    pace=Number(el('pace').value)
    limit=Math.floor(seconds*pace/60)
    el('secs').value=seconds+' s'
    el('wpm').value=pace+' wpm'
    el('room').innerHTML='Budget per script &nbsp; <b>'+limit+' words</b>'
    if(rows.length) render()
  }
  function choose(list){
    if(el('go').disabled) return
    if(list.length>8 || list.some(f=>!f.name.toLowerCase().endsWith('.txt')||f.size>1048576)){
      note('Choose up to eight .txt files, 1 MiB or smaller.');return
    }
    files=list
    rows=[]
    el('results').hidden=true
    el('clear').hidden=!files.length
    el('tray').textContent=files.map(f=>f.name).join('   ·   ')||'Drop up to eight .txt files here'
    note('')
  }
  el('files').onchange=e=>{choose([...e.target.files]);e.target.value=''}
  el('clear').onclick=()=>choose([])
  el('samples').onclick=async()=>{
    try{
      const scripts=await fetchData('/examples')
      choose(Object.entries(scripts).map(([name,text])=>new File([text],name,{type:'text/plain'})))
    }catch(e){note(e.message)}
  }
  el('drop').ondragover=e=>{e.preventDefault();el('tray').classList.add('over')}
  el('drop').ondragleave=()=>el('tray').classList.remove('over')
  el('drop').ondrop=e=>{
    e.preventDefault();el('tray').classList.remove('over');choose([...e.dataTransfer.files])
  }
  el('slot').oninput=el('pace').oninput=refresh
  refresh()
  el('go').onclick=async()=>{
    const checks=[...document.querySelectorAll('input:checked')].map(x=>x.value)
    if(!files.length) return note('Choose files or try the three example scripts.')
    if(!checks.length) return note('Select at least one check.')
    el('go').disabled=true
    document.querySelectorAll('fieldset input').forEach(x=>x.disabled=true)
    const next=[],start=performance.now()
    let cursor=0,finished=0
    note('Checking '+files.length+(files.length===1?' script…':' scripts…'))
    async function runner(){
      while(cursor<files.length){
        const i=cursor++,file=files[i],form=new FormData()
        form.append('script',file)
        checks.forEach(k=>form.append('check',k))
        try{
          const data=await fetchData('/api/cue',{method:'POST',body:form})
          next[i]={...data,name:file.name}
        }catch(e){next[i]={name:file.name,error:e.message}}
        note('Checked '+(++finished)+' of '+files.length)
      }
    }
    await Promise.all(Array.from({length:Math.min(files.length,4)},runner))
    const errors=next.filter(x=>x.error).map(x=>x.name+' · '+x.error)
    rows=next.filter(x=>!x.error);active=0
    el('go').disabled=false
    document.querySelectorAll('fieldset input').forEach(x=>x.disabled=false)
    note(errors.join(' / ')||'Checked '+rows.length+' in '+fmt(Math.round(performance.now()-start))+' ms. Select a row to see the detail.')
    el('results').hidden=!rows.length
    if(rows.length){render();el('message').scrollIntoView({block:'start'})}
  }
  function render(){
    const max=Math.max(limit*1.18,...rows.map(r=>r.tokens))
    el('rows').innerHTML=rows.map((r,i)=>{
      const n=r.tokens,rem=limit-n
      return '<button class="entry" aria-pressed="'+(i===active)+'"><b>'+safe(r.name)+'</b><span>'+
        r.source+'<small>'+fmt(r.ms)+' ms</small></span><span>'+fmt(n)+' words</span>'+
        '<div class="track '+(rem<0?'overrun':'')+'"><i style="width:'+n/max*100+
        '%"></i><em style="left:'+limit/max*100+'%"></em></div><span>'+fmt(60*n/pace)+
        ' s</span><b class="'+(rem<0?'overrun':'fits')+'">'+(rem<0?'Cut '+fmt(-rem):rem?'Fits · '+fmt(rem)+' left':'Exact fit')+'</b></button>'
    }).join('')
    document.querySelectorAll('.entry').forEach((b,i)=>b.onclick=()=>{
      active=i;render();document.querySelectorAll('.entry')[i].focus({preventScroll:true})
    })
    const r=rows[active],x=r.checks,l=x.lengths
    let parts=''
    if(l) parts+=panel('Sentence lengths','Sentence '+l.at+' is longest at '+l.peak+(l.peak===1?' word.':' words.'),
      '<dl>'+[['Mean',l.mean],['Median',l.median],['Population SD',l.sd]].map(([k,n])=>
        '<dt>'+k+'</dt><dd>'+fmt(n)+'</dd>').join('')+'</dl><h3>Sentences by length</h3>'+
        bars(l.distribution.map(([n,c])=>[n+(n===1?' word':' words'),c])))
    if(x.words) parts+=panel('Word use','Top 50 excluding stop words',bars(x.words))
    if(x.starts) parts+=panel('Openings','Top 30 including stop words',bars(x.starts))
    el('detail').innerHTML='<div class="line"><h2>'+safe(r.name)+'</h2><small>'+r.lines+(r.lines===1?' sentence':' sentences')+
      ' · SHA-256 '+r.digest.slice(0,12)+'…</small></div><div class="grid">'+parts+'</div>'
  }
}
async function archive(send){
  el('publish').disabled=el('reload').disabled=true
  note(send?'Transferring new scripts…':'Reading the archive…')
  try{
    let status='Latest published totals'
    if(send){
      const event=await fetchData('/api/publish',{method:'POST',headers:{'X-Spool':'desk'}})
      status='Added '+event.added+(event.added===1?' script':' scripts')
    }
    const d=await fetchData('/api/archive'),s=d.summary
    const rank=(title,caption,items)=>panel(title,caption,table(['Word','Uses','Scripts'],items.map(x=>[x.label,x.uses,x.coverage])))
    el('archive').innerHTML='<div class="stats">'+[['Scripts',s.scripts],['Words',s.words],['Fit in 20 s',s.fits],['Sentences',s.sentences],
      ['Mean words',s.mean],['Over 16 words',s.long_lines]].map(([k,n])=>'<div><strong>'+fmt(n)+'</strong><small>'+k+'</small></div>').join('')+'</div>'+
      panel('Transfer log','Times in UTC · 20 most recent runs',table(['Date and time','Trigger','Added','Total'],d.events.map(x=>[x.utc.slice(0,19).replace('T',' '),x.via,x.added,x.total])))+
      '<div class="grid">'+panel('Airtime','Estimated total of '+fmt(s.seconds120)+' seconds',bars(d.slots.map(x=>[x.slot,x.scripts])))+
      rank('Common openings','Across each script’s top 30',d.starts)+rank('Recurring words','Across each script’s top 50',d.words)+'</div>'
    note(status+' · '+d.parts+(d.parts===1?' Parquet batch':' Parquet batches'))
  }catch(e){note(e.message)}
  finally{el('publish').disabled=el('reload').disabled=false}
}
if(el('go')) desk()
else {el('reload').onclick=()=>archive(false);el('publish').onclick=()=>archive(true);archive(false)}
