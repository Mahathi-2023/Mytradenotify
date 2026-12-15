function marketStaleNote(data){
  if(!data||!data.stale)return '';
  const saved=data.saved_at?(typeof formatDateTime12==='function'?formatDateTime12(data.saved_at,data.saved_at):data.saved_at):'earlier';
  const safe=String(saved).replace(/[&<>"']/g,'');
  return '<div style="font-size:12px;color:#b45309;margin-top:4px">&#9888; Live data is temporarily unavailable. Showing saved data from '+safe+'.</div>';
}
