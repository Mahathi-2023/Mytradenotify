let marketStatusRequestId=0;

function escapeStatusText(value){
  return String(value===null||value===undefined?'':value).replace(/[&<>"']/g,function(ch){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch];
  });
}

function formatStatusDuration(seconds){
  const total=Math.max(0,Number(seconds)||0);
  const days=Math.floor(total/86400);
  const hours=Math.floor((total%86400)/3600);
  const minutes=Math.floor((total%3600)/60);
  if(days>0)return days+'d '+hours+'h';
  if(hours>0)return hours+'h '+minutes+'m';
  return minutes+'m';
}

function formatStatusDate(iso){
  const parsed=new Date(iso+'T00:00:00');
  return isNaN(parsed.getTime())?iso:parsed.toLocaleDateString('en-US',{month:'short',day:'numeric'});
}

function renderMarketStatus(data){
  const box=document.getElementById('marketStatus');
  if(!box)return;
  const colors={'Open':'#15803d','Pre-open':'#a16207','Closed':'#64748b','Holiday':'#7c3aed'};
  const cards=(data.markets||[]).map(function(market){
    const color=colors[market.status]||'#475569';
    const selected=market.country===data.selected_country;
    const reason=market.reason?' ('+escapeStatusText(market.reason)+')':'';
    const next=market.next_event?escapeStatusText(market.next_event.label)+' in '+formatStatusDuration(market.next_event.seconds):'';
    const holiday=market.next_holiday?'Next holiday: '+formatStatusDate(market.next_holiday.date)+' - '+escapeStatusText(market.next_holiday.name):'';
    const note=market.calendar_note?'<div style="color:#b45309;font-size:12px">&#9888; '+escapeStatusText(market.calendar_note)+'</div>':'';
    return '<div class="market-status-card" style="border:1px solid '+(selected?'#2563eb':'#d8e1ef')+';border-radius:8px;padding:8px 10px;background:#fff">'
      +'<div class="market-index-name">'+escapeStatusText(market.name)+' - '+escapeStatusText(market.exchange)+'</div>'
      +'<div style="font-size:18px;font-weight:bold;color:'+color+'">'+escapeStatusText(market.status)+reason+'</div>'
      +'<div style="font-size:12px;color:#475569">'+next+'</div>'
      +'<div style="font-size:12px;color:#64748b">Hours '+escapeStatusText(market.session.open)+'-'+escapeStatusText(market.session.close)+' ('+escapeStatusText(market.timezone)+'), pre-open from '+escapeStatusText(market.session.pre_open)+'</div>'
      +'<div style="font-size:12px;color:#64748b">'+holiday+'</div>'+note+'</div>';
  }).join('');
  box.innerHTML='<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px">'+cards+'</div>';
}

async function loadMarketStatus(country){
  const box=document.getElementById('marketStatus');
  if(!box)return;
  const selected=country||document.getElementById('country')?.value||'US';
  const requestId=++marketStatusRequestId;
  try{
    const response=await fetch('/api/market-status?country='+encodeURIComponent(selected),{headers:{'Accept':'application/json'},redirect:'follow'});
    const data=await response.json();
    if(requestId!==marketStatusRequestId)return;
    if(!response.ok||!data.success){box.innerHTML='<div class="market-overview-loading">Market status unavailable.</div>';return;}
    renderMarketStatus(data);
  }catch(error){
    if(requestId===marketStatusRequestId)box.innerHTML='<div class="market-overview-loading">Market status unavailable.</div>';
  }
}

loadMarketStatus();
setInterval(function(){loadMarketStatus();},60000);
