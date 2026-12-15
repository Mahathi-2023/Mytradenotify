let marketBreadthRequestId=0;

function renderMarketBreadth(data){
  const box=document.getElementById('marketBreadth');
  if(!box)return;
  const advancePercent=Number(data.advance_percent)||0;
  const declinePercent=Number(data.decline_percent)||0;
  const unchangedPercent=Math.max(0,100-advancePercent-declinePercent);
  box.innerHTML='<div class="market-index-name">Advances vs Declines ('+Number(data.total)+' tracked stocks)</div>'
    +'<div class="market-breadth-bar"><span style="width:'+advancePercent+'%;background:#15803d"></span><span style="width:'+unchangedPercent+'%;background:#94a3b8"></span><span style="width:'+declinePercent+'%;background:#b91c1c"></span></div>'
    +'<div class="market-breadth-counts"><span class="market-index-change-positive">Advances: '+Number(data.advances)+'</span><span>Unchanged: '+Number(data.unchanged)+'</span><span class="market-index-change-negative">Declines: '+Number(data.declines)+'</span></div>'+(typeof marketStaleNote==='function'?marketStaleNote(data):'');
}

async function loadMarketBreadth(country){
  const box=document.getElementById('marketBreadth');
  if(!box)return;
  const selected=country||document.getElementById('country')?.value||'US';
  const requestId=++marketBreadthRequestId;
  try{
    const response=await fetch('/api/market-breadth?country='+encodeURIComponent(selected),{headers:{'Accept':'application/json'},redirect:'follow'});
    const data=await response.json();
    if(requestId!==marketBreadthRequestId)return;
    if(!response.ok||!data.success){box.innerHTML='<div class="market-overview-loading">Advances and declines unavailable.</div>';return;}
    renderMarketBreadth(data);
  }catch(error){
    if(requestId===marketBreadthRequestId)box.innerHTML='<div class="market-overview-loading">Advances and declines unavailable.</div>';
  }
}

loadMarketBreadth();
setInterval(function(){loadMarketBreadth();},300000);
