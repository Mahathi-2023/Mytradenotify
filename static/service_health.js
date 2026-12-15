function formatHealthAge(seconds){
  if(seconds===null||seconds===undefined)return 'Not available';
  if(seconds<60)return seconds+'s';
  if(seconds<3600)return Math.floor(seconds/60)+'m';
  if(seconds<86400)return Math.floor(seconds/3600)+'h '+Math.floor((seconds%3600)/60)+'m';
  return Math.floor(seconds/86400)+'d '+Math.floor((seconds%86400)/3600)+'h';
}

function escapeHealthText(value){
  return String(value===null||value===undefined?'':value).replace(/[&<>"']/g,function(ch){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch];
  });
}

function renderServiceHealth(health){
  const summary=document.getElementById('serviceHealthSummary');
  const warnings=document.getElementById('serviceHealthWarnings');
  const schedulers=document.getElementById('serviceHealthSchedulers');
  const freshness=document.getElementById('serviceHealthFreshness');
  const errors=document.getElementById('serviceHealthErrors');
  if(!summary||!warnings||!schedulers||!freshness||!errors)return;
  const healthy=health.status==='healthy';
  summary.innerHTML='<strong>Status:</strong> <span style="color:'+(healthy?'#166534':'#b45309')+';font-weight:bold">'+(healthy?'Healthy':'Degraded')+'</span> | <strong>Uptime:</strong> '+formatHealthAge(health.uptime_seconds)+' | <strong>Last live check:</strong> '+(health.last_live_alert_check?formatDateTime12(health.last_live_alert_check,'Not available'):'Not yet run');
  warnings.innerHTML=(health.warnings||[]).map(function(text){return '<div style="color:#b45309">&#9888; '+escapeHealthText(text)+'</div>';}).join('');
  schedulers.innerHTML=(health.schedulers||[]).map(function(item){
    return '<tr><td>'+escapeHealthText(item.label)+'</td><td style="color:'+(item.alive?'#166534':'#b91c1c')+'">'+(item.alive?'Running':'Stopped')+'</td></tr>';
  }).join('');
  freshness.innerHTML=(health.data_freshness||[]).map(function(row){
    return '<tr><td>'+escapeHealthText(row.kind)+'</td><td>'+escapeHealthText(row.country)+'</td><td>'+(row.last_updated?formatDateTime12(row.last_updated,'Not available'):'Not available')+'</td><td style="color:'+(row.stale?'#b45309':'#166534')+'">'+(row.stale?'Stale':'Fresh')+'</td></tr>';
  }).join('');
  errors.innerHTML=(health.recent_errors||[]).slice(0,5).map(function(item){
    return '<div>'+escapeHealthText(formatDateTime12(item.time,item.time))+' - '+escapeHealthText(item.source)+': '+escapeHealthText(item.message)+'</div>';
  }).join('')||'<div>No recent errors.</div>';
}

async function loadServiceHealth(){
  try{
    const response=await fetch('/api/service-health',{headers:{'Accept':'application/json'},redirect:'follow'});
    if(!response.ok)return;
    renderServiceHealth(await response.json());
  }catch(error){
    const summary=document.getElementById('serviceHealthSummary');
    if(summary)summary.textContent='Service health unavailable.';
  }
}

loadServiceHealth();
setInterval(loadServiceHealth,60000);
