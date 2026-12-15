let marketActiveVolumeRequestId=0;

function escapeVolumeText(value){
  return String(value===null||value===undefined?'':value).replace(/[&<>"']/g,function(ch){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch];
  });
}

function formatActiveVolume(value){
  const number=Number(value)||0;
  if(number>=1e9)return (number/1e9).toFixed(2)+'B';
  if(number>=1e6)return (number/1e6).toFixed(2)+'M';
  if(number>=1e3)return (number/1e3).toFixed(1)+'K';
  return String(Math.round(number));
}

function renderMarketActiveVolume(data){
  const box=document.getElementById('marketActiveVolume');
  if(!box)return;
  const rows=(data.rows||[]).map(function(row,index){
    const change=row.change_percent;
    const changeClass=change>0?'market-index-change-positive':change<0?'market-index-change-negative':'';
    const changeText=(change===null||change===undefined)?'-':(change>=0?'+':'')+Number(change).toFixed(2)+'%';
    const relative=(row.relative_volume===null||row.relative_volume===undefined)?'-':Number(row.relative_volume).toFixed(2)+'x';
    return '<tr><td>'+(index+1)+'</td><td><strong>'+escapeVolumeText(row.symbol)+'</strong> <span style="color:#64748b">'+escapeVolumeText(row.name)+'</span></td><td style="text-align:right">'+formatActiveVolume(row.volume)+'</td><td style="text-align:right">'+relative+'</td><td class="'+changeClass+'" style="text-align:right">'+changeText+'</td></tr>';
  }).join('')||'<tr><td colspan="5" style="color:#64748b">No volume data.</td></tr>';
  box.innerHTML='<div class="market-index-name">Most Active by Volume</div><table><thead><tr><th>#</th><th>Stock</th><th style="text-align:right">Volume</th><th style="text-align:right">vs Avg</th><th style="text-align:right">Change</th></tr></thead><tbody>'+rows+'</tbody></table>'+(typeof marketStaleNote==='function'?marketStaleNote(data):'');
}

async function loadMarketActiveVolume(country){
  const box=document.getElementById('marketActiveVolume');
  if(!box)return;
  const selected=country||document.getElementById('country')?.value||'US';
  const requestId=++marketActiveVolumeRequestId;
  try{
    const response=await fetch('/api/market-active-volume?country='+encodeURIComponent(selected),{headers:{'Accept':'application/json'},redirect:'follow'});
    const data=await response.json();
    if(requestId!==marketActiveVolumeRequestId)return;
    if(!response.ok||!data.success){box.innerHTML='<div class="market-overview-loading">Active-volume rankings unavailable.</div>';return;}
    renderMarketActiveVolume(data);
  }catch(error){
    if(requestId===marketActiveVolumeRequestId)box.innerHTML='<div class="market-overview-loading">Active-volume rankings unavailable.</div>';
  }
}

loadMarketActiveVolume();
setInterval(function(){loadMarketActiveVolume();},300000);
