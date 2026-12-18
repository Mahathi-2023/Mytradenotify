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

function renderRetryStatus(jobs){
  const retries=document.getElementById('serviceHealthRetries');
  if(!retries)return;
  retries.innerHTML=(jobs||[]).map(function(job){
    const failed=Number(job.consecutive_failures)>0;
    const state=job.state==='retry scheduled'&&job.next_retry_at
      ? 'Retry at '+formatDateTime12(job.next_retry_at,job.next_retry_at)
      : job.state;
    const lastAttempt=job.last_attempt?formatDateTime12(job.last_attempt,'Not available'):'Not yet attempted';
    const lastError=job.last_error||'None';
    return '<tr><td>'+escapeHealthText(job.label)+'</td><td style="color:'+(failed?'#b91c1c':job.state==='running'?'#1d4ed8':'#166534')+'">'+escapeHealthText(state)+'</td><td>'+escapeHealthText(job.attempt_count||0)+' ('+escapeHealthText(job.consecutive_failures||0)+' failures)</td><td>'+escapeHealthText(lastAttempt)+'</td><td>'+escapeHealthText(job.next_retry_at?formatDateTime12(job.next_retry_at,job.next_retry_at):'—')+'</td><td>'+escapeHealthText(lastError)+'</td></tr>';
  }).join('')||'<tr><td colspan="6">No retry-managed jobs are registered.</td></tr>';
}

function renderServiceHealth(health){
  const summary=document.getElementById('serviceHealthSummary');
  const warnings=document.getElementById('serviceHealthWarnings');
  const schedulers=document.getElementById('serviceHealthSchedulers');
  const freshness=document.getElementById('serviceHealthFreshness');
  const errors=document.getElementById('serviceHealthErrors');
  if(!summary||!warnings||!schedulers||!freshness||!errors)return;
  const healthy=health.status==='healthy';
  summary.innerHTML='<strong>Status:</strong> <span style="color:'+(healthy?'#166534':'#b45309')+';font-weight:bold">'+(healthy?'Healthy':'Degraded')+'</span> | <strong>Service uptime:</strong> '+formatHealthAge(health.uptime_seconds)+' | <strong>Last live check:</strong> '+(health.last_live_alert_check?formatDateTime12(health.last_live_alert_check,'Not available'):'Not yet run');
  warnings.innerHTML=(health.warnings||[]).map(function(text){return '<div style="color:#b45309">&#9888; '+escapeHealthText(text)+'</div>';}).join('');
  schedulers.innerHTML=(health.schedulers||[]).map(function(item){
    return '<tr><td>'+escapeHealthText(item.label)+'</td><td style="color:'+(item.alive?'#166534':'#b91c1c')+'">'+(item.alive?'Running':'Stopped')+'</td></tr>';
  }).join('');
  renderRetryStatus(health.retry_jobs);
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
