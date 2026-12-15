let sectorHeatmapRequestId=0;
let sectorHeatmapTimer=null;

function escapeSectorText(value){
  return String(value===null||value===undefined?'':value).replace(/[&<>"']/g,function(ch){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch];
  });
}

function sectorHeatColor(change){
  const value=Number(change)||0;
  const strength=Math.min(Math.abs(value)/3,1);
  const alpha=(0.25+0.65*strength).toFixed(2);
  if(value>0)return 'rgba(21,128,61,'+alpha+')';
  if(value<0)return 'rgba(185,28,28,'+alpha+')';
  return 'rgba(148,163,184,0.35)';
}

function renderSectorHeatmap(data){
  const box=document.getElementById('sectorHeatmap');
  if(!box)return;
  const sectors=data.sectors||[];
  const tiles=sectors.map(function(row){
    const change=Number(row.average_change);
    return '<div style="flex:'+Math.max(1,Number(row.count))+' 1 150px;min-height:78px;padding:8px 10px;border-radius:8px;background:'+sectorHeatColor(change)+';color:#0f172a">'
      +'<div style="font-weight:bold;font-size:13px">'+escapeSectorText(row.sector)+'</div>'
      +'<div style="font-size:18px;font-weight:bold">'+(change>=0?'+':'')+change.toFixed(2)+'%</div>'
      +'<div style="font-size:12px">'+Number(row.count)+' stocks &middot; '+Number(row.advances)+' up / '+Number(row.declines)+' down</div></div>';
  }).join('');
  const note=data.loading?'Classifying sectors: '+Number(data.classified)+' of '+Number(data.total)+' stocks so far...'
    :Number(data.classified)+' of '+Number(data.total)+' tracked stocks have a sector (funds and unlisted types are excluded).';
  box.innerHTML='<div class="market-index-name">Sector Heatmap (average daily change)</div>'
    +'<div style="display:flex;flex-wrap:wrap;gap:6px;margin:8px 0">'+(tiles||'<div class="market-overview-loading">Looking up sectors...</div>')+'</div>'
    +'<div style="font-size:12px;color:#64748b">'+escapeSectorText(note)+'</div>'+(typeof marketStaleNote==='function'?marketStaleNote(data):'');
}

async function loadSectorHeatmap(country){
  const box=document.getElementById('sectorHeatmap');
  if(!box)return;
  if(sectorHeatmapTimer){clearTimeout(sectorHeatmapTimer);sectorHeatmapTimer=null;}
  const selected=country||document.getElementById('country')?.value||'US';
  const requestId=++sectorHeatmapRequestId;
  let delay=300000;
  try{
    const response=await fetch('/api/sector-heatmap?country='+encodeURIComponent(selected),{headers:{'Accept':'application/json'},redirect:'follow'});
    const data=await response.json();
    if(requestId!==sectorHeatmapRequestId)return;
    if(!response.ok||!data.success){box.innerHTML='<div class="market-overview-loading">Sector heatmap unavailable.</div>';}
    else{renderSectorHeatmap(data);if(data.loading)delay=15000;}
  }catch(error){
    if(requestId!==sectorHeatmapRequestId)return;
    box.innerHTML='<div class="market-overview-loading">Sector heatmap unavailable.</div>';
  }
  if(requestId===sectorHeatmapRequestId)sectorHeatmapTimer=setTimeout(function(){loadSectorHeatmap();},delay);
}

loadSectorHeatmap();
