let marketVolatilityRequestId=0;

function renderMarketVolatility(data){
  const box=document.getElementById('marketVolatility');
  if(!box)return;
  const colors={Low:'#15803d',Moderate:'#a16207',High:'#c2410c',Extreme:'#b91c1c'};
  const levelColor=colors[data.level]||'#475569';
  let html='<div class="market-index-name">Market Volatility ('+String(data.benchmark||'').replace(/[<>&"']/g,'')+')</div><div class="market-breadth-counts" style="margin-top:6px">';
  if(data.implied){
    const change=data.implied.change;
    const changeText=(change===null||change===undefined)?'':' ('+(change>=0?'+':'')+Number(change).toFixed(2)+')';
    html+='<span>'+String(data.implied.name).replace(/[<>&"']/g,'')+': '+Number(data.implied.value).toFixed(2)+changeText+'</span>';
  }
  if(data.realized_volatility!==null&&data.realized_volatility!==undefined){
    html+='<span>'+Number(data.realized_window_days)+'-day realized: '+Number(data.realized_volatility).toFixed(2)+'%</span>';
  }
  if(data.level)html+='<span style="color:'+levelColor+'">Level: '+String(data.level).replace(/[<>&"']/g,'')+'</span>';
  box.innerHTML=html+'</div>'+(typeof marketStaleNote==='function'?marketStaleNote(data):'');
}

async function loadMarketVolatility(country){
  const box=document.getElementById('marketVolatility');
  if(!box)return;
  const selected=country||document.getElementById('country')?.value||'US';
  const requestId=++marketVolatilityRequestId;
  try{
    const response=await fetch('/api/market-volatility?country='+encodeURIComponent(selected),{headers:{'Accept':'application/json'},redirect:'follow'});
    const data=await response.json();
    if(requestId!==marketVolatilityRequestId)return;
    if(!response.ok||!data.success){box.innerHTML='<div class="market-overview-loading">Market volatility unavailable.</div>';return;}
    renderMarketVolatility(data);
  }catch(error){
    if(requestId===marketVolatilityRequestId)box.innerHTML='<div class="market-overview-loading">Market volatility unavailable.</div>';
  }
}

loadMarketVolatility();
setInterval(function(){loadMarketVolatility();},300000);
