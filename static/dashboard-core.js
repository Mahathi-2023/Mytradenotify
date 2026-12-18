let resultClearTimer = null;

function scheduleResultClear(delayMs = 5000) {
  const result = document.getElementById('actionResult');
  if (resultClearTimer) clearTimeout(resultClearTimer);
  resultClearTimer = setTimeout(() => { if (result && result.dataset.notice !== '1') result.textContent = ''; }, delayMs);
}
function formatTimeOnly(value, fallback='Not yet generated') {
  if (!value) return fallback;
  const text = String(value); const timePart = text.includes('T') ? text.split('T')[1] : (text.split(' ')[1] || '');
  const pieces = timePart.split(':'); if (pieces.length < 2) return text;
  const hour24 = Number(pieces[0]); if (Number.isNaN(hour24)) return text;
  return `${String(hour24 % 12 || 12).padStart(2,'0')}:${pieces[1]} ${hour24 >= 12 ? 'PM' : 'AM'}`;
}
function formatDateTime12(value, fallback='Not available') {
  if (!value) return fallback;
  const text=String(value), parts=text.includes('T')?text.split('T'):text.split(' ');
  if(parts.length<2)return text;
  const pieces=parts[1].split(':'); if(pieces.length<2)return `${parts[0]} ${parts[1]}`;
  const hour24=Number(pieces[0]); if(Number.isNaN(hour24))return `${parts[0]} ${parts[1]}`;
  return `${parts[0]} ${String(hour24%12||12).padStart(2,'0')}:${pieces[1]}:${pieces[2]||'00'} ${hour24>=12?'PM':'AM'}`;
}
function formatNumber(value,digits=2){if(value===null||value===undefined||value==='')return '-';const num=Number(value);return Number.isNaN(num)?'-':num.toLocaleString(undefined,{minimumFractionDigits:digits,maximumFractionDigits:digits});}
function formatCompactNumber(value){if(value===null||value===undefined||value==='')return '-';const num=Number(value);return Number.isNaN(num)?'-':num.toLocaleString(undefined,{notation:'compact',maximumFractionDigits:2});}
function formatPercentFromDecimal(value){if(value===null||value===undefined||value==='')return '-';const num=Number(value);return Number.isNaN(num)?'-':`${(num*100).toFixed(2)}%`;}
function toText(value,fallback='-'){if(value===null||value===undefined)return fallback;const text=String(value).trim();return text?text:fallback;}
function escapeHtml(value){return String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');}
function asList(value){if(Array.isArray(value))return value.map(item=>String(item||'').trim()).filter(Boolean);const text=String(value||'').trim();return text?[text]:[];}
function setActionResult(message,isSuccess=true){const result=document.getElementById('actionResult');if(!result)return;result.textContent=message||'';result.style.color=isSuccess?'#15803d':'#b91c1c';scheduleResultClear();}
function updateFeedbackState(){const panel=document.getElementById('feedbackBox');const text=document.getElementById('feedbackText');const button=document.getElementById('feedbackSend');if(!panel||!text||!button)return;button.disabled=panel.classList.contains('hidden')||!text.value.trim();}
function toggleFeedbackPanel(button){const panel=document.getElementById('feedbackBox');if(!panel)return;panel.classList.toggle('hidden');updateFeedbackState();if(button)button.classList.toggle('active',!panel.classList.contains('hidden'));}
async function sendFeedback(){const text=document.getElementById('feedbackText');if(!text||!text.value.trim())return setActionResult('Please enter feedback.',false);try{const response=await fetch('/api/feedback',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({feedback:text.value})});const data=await response.json();setActionResult(data.message||'Feedback submitted.',data.success);}catch(error){setActionResult('Unable to send feedback.',false);}}
async function refreshStatus(){try{const response=await fetch('/api/status',{headers:{'Accept':'application/json'},redirect:'follow'});if(!response.ok)return;const status=await response.json();document.getElementById('serviceStatus').textContent=status.running?'Running':'Stopped';document.getElementById('startedAt').textContent=formatDateTime12(status.started_at,'Not available');}catch(error){document.getElementById('serviceStatus').textContent='Unavailable';document.getElementById('startedAt').textContent='Not available';}}

async function loadMarketOverview(country) {
  const box = document.getElementById('marketOverview');
  if (!box) return;
  try {
    const selected = country || document.getElementById('country')?.value || 'US';
    const response = await fetch(`/api/market-overview?country=${encodeURIComponent(selected)}`, {headers:{'Accept':'application/json'}, redirect:'follow'});
    const data = await response.json();
    if (!response.ok || !data.success || !Array.isArray(data.indexes) || !data.indexes.length) {
      box.innerHTML = '<div class="market-overview-loading">Index movements unavailable.</div>'; return;
    }
    box.innerHTML = data.indexes.map(index => {
      const positive = Number(index.change_percent) >= 0;
      const changeClass = positive ? 'market-index-change-positive' : 'market-index-change-negative';
      const sign = positive ? '+' : '';
      return `<div class="market-index-card"><div class="market-index-name">${escapeHtml(index.name)}</div><div class="market-index-price">${formatNumber(index.price)}</div><div class="${changeClass}">${sign}${formatNumber(index.change)} (${sign}${formatNumber(index.change_percent)}%)</div></div>`;
    }).join('');
  } catch (error) {
    box.innerHTML = '<div class="market-overview-loading">Index movements unavailable.</div>';
  }
}

function initDashboard(){
  refreshStatus();
  const savedCountry=typeof initDashboardPreferences==='function'?initDashboardPreferences():null;
  const countrySelect=document.getElementById('country');
  const country=savedCountry||countrySelect?.value||'US';
  if(typeof setCountry==='function'){
    setTimeout(()=>setCountry(country),250);
    setTimeout(()=>setCountry(country),5000);
  }
  setInterval(refreshStatus,30000);
  setInterval(() => loadMarketOverview(), 30000);
}

if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',initDashboard,{once:true});
else initDashboard();
