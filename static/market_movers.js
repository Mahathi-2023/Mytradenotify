let marketMoversRequestId=0;

function escapeMoversText(value){
  return String(value===null||value===undefined?'':value).replace(/[&<>"']/g,function(ch){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch];
  });
}

function renderMoversList(title,rows,cssClass){
  const body=(rows||[]).map(function(row){
    const value=Number(row.change_percent);
    return '<tr><td><strong>'+escapeMoversText(row.symbol)+'</strong> <span style="color:#64748b">'+escapeMoversText(row.name)+'</span></td><td class="'+cssClass+'" style="text-align:right">'+(value>=0?'+':'')+value.toFixed(2)+'%</td></tr>';
  }).join('')||'<tr><td colspan="2" style="color:#64748b">None today.</td></tr>';
  return '<div><div class="market-index-name">'+title+'</div><table><tbody>'+body+'</tbody></table></div>';
}

function renderMarketMovers(data){
  const box=document.getElementById('marketMovers');
  if(!box)return;
  box.innerHTML='<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px">'
    +renderMoversList('Top Gainers','gainers' in data?data.gainers:[],'market-index-change-positive')
    +renderMoversList('Top Losers','losers' in data?data.losers:[],'market-index-change-negative')
    +'</div>'+(typeof marketStaleNote==='function'?marketStaleNote(data):'');
}

async function loadMarketMovers(country){
  const box=document.getElementById('marketMovers');
  if(!box)return;
  const selected=country||document.getElementById('country')?.value||'US';
  const requestId=++marketMoversRequestId;
  try{
    const response=await fetch('/api/market-movers?country='+encodeURIComponent(selected),{headers:{'Accept':'application/json'},redirect:'follow'});
    const data=await response.json();
    if(requestId!==marketMoversRequestId)return;
    if(!response.ok||!data.success){box.innerHTML='<div class="market-overview-loading">Top gainers and losers unavailable.</div>';return;}
    renderMarketMovers(data);
  }catch(error){
    if(requestId===marketMoversRequestId)box.innerHTML='<div class="market-overview-loading">Top gainers and losers unavailable.</div>';
  }
}

loadMarketMovers();
setInterval(function(){loadMarketMovers();},300000);
