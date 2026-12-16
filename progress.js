(() => {
  'use strict';
  const repo='https://github.com/storytold/filmcraft/';
  const statuses=Array.from($('status').options,o=>o.value).slice(1,-1);
  const ids=rows.map(r=>r.cells[0].querySelector('b').textContent);
  const priorityCards=Array.from(document.querySelectorAll('.stats>div')).slice(2);
  const cacheKey='filmcraft-progress-v1';
  let current=null, busy=false, failed=false;
  function element(tag,text,cls){
    const el=document.createElement(tag);
    if(text!==undefined)el.textContent=text;
    if(cls)el.className=cls;
    return el;
  }
  function link(type,n,label){
    const a=element('a',label);
    a.href=repo+type+'/'+n;
    return a;
  }
  function valid(d){
    const record=x=>x&&Number.isSafeInteger(x.number)&&x.number>0&&typeof x.title==='string'&&Number.isFinite(Date.parse(x.updatedAt));
    return d&&d.version===1&&Date.parse(d.syncedAt)<=Date.now()+300000&&Array.isArray(d.notes)
      &&Object.keys(d.checks).length===ids.length&&Object.values(d.issues).every(record)&&Object.values(d.pulls).every(record)
      &&ids.every(id=>{
        const c=d.checks[id];
        return c&&statuses.includes(c.status)&&c.checked===(c.status==='Completed')&&d.issues[c.issue]?.number===c.issue
          &&[...c.prs,...c.related].every(n=>d.pulls[n]?.number===n);
      });
  }
  function pct(done,total){
    return (done===0||done===total?String(done?100:0):(100*done/total).toFixed(1).replace(/\.0$/,''))+'%';
  }
  function relative(stamp){
    const minutes=Math.max(0,Math.floor((Date.now()-Date.parse(stamp))/60000));
    if(minutes<1)return 'just now';
    if(minutes<60)return minutes+' min ago';
    if(minutes<1440)return Math.floor(minutes/60)+'h ago';
    return Math.floor(minutes/1440)+'d ago';
  }
  function freshness(){
    const f=$('fresh');
    const age=current?Date.now()-Date.parse(current.syncedAt):Infinity;
    const stale=age>=1800000;
    f.dataset.warn=String(stale||failed||Boolean(current?.notes.length));
    f.textContent=current?((stale?'Stale · ':failed?'Offline · ':'')+'Synced '+relative(current.syncedAt)):failed?'Snapshot unavailable':'Checking GitHub snapshot…';
    f.title=current?'Last successful GitHub check · '+new Date(current.syncedAt).toLocaleString():'View workflow runs';
    const notes=current?[...current.notes]:[];
    if(stale&&current)notes.unshift('No successful sync in 30 minutes. Showing the last valid snapshot. Check sync history for delays or missing IDs.');
    else if(failed)notes.unshift(current?'Could not refresh. Showing saved progress.':'Progress unavailable. Check sync history or retry. The register remains readable.');
    $('alert').textContent=notes.join(' · ');
    $('alert').hidden=!notes.length;
  }
  function prLabel(p){
    return p.state==='MERGED'?'Merged':p.state==='CLOSED'?'Closed':p.isDraft?'Draft':'Open';
  }
  function render(d){
    current=d;
    const totals={};
    const groups={};
    let completed=0;
    rows.forEach((row,i)=>{
      const c=d.checks[ids[i]],issue=d.issues[c.issue];
      const a= row.cells[4].querySelector('a');
      a.href=repo+'issues/'+c.issue;
      a.textContent='Audit #'+c.issue;
      a.title=issue.title;
      const cell=row.cells[2];
      const flag=element('span',c.status,'flag');
      flag.dataset.state=c.status;
      cell.replaceChildren(flag,element('small','Issue '+issue.state.toLowerCase()));
      const dates=[Date.parse(issue.updatedAt)];
      for(const n of [...c.prs,...c.related]){
        const pr=d.pulls[n];
        dates.push(Date.parse(pr.updatedAt));
        const a=link('pull',n,(c.related.includes(n)?'Related · ':'')+prLabel(pr)+' #'+n);
        a.title=pr.title;
        cell.append(a);
      }
      row.dataset.status=c.status;
      row.dataset.changed=Math.max(...dates);
      completed+=Number(c.checked);
      for(const [map,key] of [[totals,row.dataset.priority],[groups,row.dataset.branch]]){
        const bucket=map[key]??={done:0,total:0};
        bucket.total++;
        bucket.done+=Number(c.checked);
      }
    });
    $('percent').textContent=pct(completed,rows.length);
    $('overall').firstElementChild.style.width=(completed*100/rows.length)+'%';
    $('finished').textContent=completed+' of '+rows.length+' completed';
    $('pending').textContent=(rows.length-completed)+' remaining';
    priorityCards.forEach(card=>{
      const group=totals[card.firstElementChild.textContent];
      card.querySelector('small').textContent=group.done+' done · '+pct(group.done,group.total);
    });
    $('streams').replaceChildren();
    for(const opt of Array.from($('area').options).slice(1)){
      const count=groups[opt.value];
      if(!count)continue;
      const button=element('button');
      const bar=element('span',undefined,'track');
      const fill=element('span');
      fill.style.width=(count.done*100/count.total)+'%';
      bar.append(fill);
      button.append(element('span',opt.textContent),element('span',count.done+' / '+count.total),bar);
      button.onclick=()=>{reset();$('area').value=opt.value;update();$('checks').scrollIntoView();$('area').focus({preventScroll:true})};
      $('streams').append(button);
    }
    const items=[...Object.values(d.issues),...Object.values(d.pulls)];
    items.sort((a,b)=>Date.parse(b.updatedAt)-Date.parse(a.updatedAt));
    $('history').replaceChildren();
    for(const item of items){
      const pr='isDraft' in item;
      const title=item.title.replace(/^Tracking: FilmCraft feature-film (?:readiness )?audit\s*(?:\d+|[AB])?\s*·?\s*/i,'');
      const entry=element('div');
      const ref=link(pr?'pull':'issues',item.number,(pr?'PR ':'Issue ')+'#'+item.number+' · '+title);
      const caption=element('small',(pr?prLabel(item):item.state==='OPEN'?'Open':'Closed')+' · Updated '+new Date(item.updatedAt).toLocaleString('en-GB',{dateStyle:'medium',timeStyle:'short'}));
      entry.append(ref,caption);
      for(const n of item.prs||[]){
        const p=d.pulls[n];
        entry.append(link('pull',n,prLabel(p)+' PR #'+n+' · '+p.title));
      }
      $('history').append(entry);
    }
    searchable=rows.map(row=>row.textContent.toLowerCase());
    update();
  }
  async function refresh(){
    if(busy||document.hidden)return;
    busy=true;
    $('refresh').disabled=true;
    try{
      const r=await fetch('progress.json?t='+Math.floor(Date.now()/30000),{cache:'no-store',signal:AbortSignal.timeout(15000)});
      if(!r.ok)throw Error('Snapshot unavailable');
      const d=await r.json();
      if(!valid(d))throw Error('Invalid snapshot');
      if(!current||d.syncedAt>current.syncedAt){
        render(d);
        try{localStorage.setItem(cacheKey,JSON.stringify(d))}catch{}
      }
      failed=false;
    }catch{failed=true}
    finally{busy=false;$('refresh').disabled=false;freshness()}
  }
  try{
    const cached=JSON.parse(localStorage.getItem(cacheKey));
    if(valid(cached))render(cached);
  }catch{}
  $('refresh').onclick=refresh;
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
  setInterval(()=>{if(!document.hidden){freshness();refresh()}},30000);
  freshness();
  refresh();
})();
