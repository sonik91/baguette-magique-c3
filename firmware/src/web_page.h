// Page servie par la baguette (une seule page, sans dependance externe : elle doit marcher
// aussi sur le point d'acces de configuration, sans Internet).
#pragma once

#include <Arduino.h>

static const char WEB_PAGE[] PROGMEM = R"HTML(<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Baguette</title>
<style>
:root{--bg:#f6f3ee;--card:#fff;--fg:#2a211b;--mut:#7a6d62;--acc:#8a4b1f;--ok:#2e7d4f;--bad:#b3261e;--line:#e5ddd3}
@media(prefers-color-scheme:dark){:root{--bg:#191512;--card:#241e1a;--fg:#efe6dc;--mut:#a5978a;--acc:#e0a06a;--ok:#6fcf97;--bad:#ff8a80;--line:#3a312a}}
*{box-sizing:border-box}body{margin:0;font:15px system-ui,sans-serif;background:var(--bg);color:var(--fg)}
header{padding:14px 16px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}h1{font-size:19px;margin:0;flex:1}
nav{display:flex;gap:4px;padding:0 12px;flex-wrap:wrap}nav button{background:none;border:0;padding:8px 12px;border-radius:8px;color:var(--mut);font:inherit;cursor:pointer}
nav button.on{background:var(--card);color:var(--fg);font-weight:600}
main{padding:12px;max-width:760px;margin:auto}section{display:none}section.on{display:block}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin-bottom:12px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
.kv b{display:block;font-size:12px;color:var(--mut);font-weight:500}.kv span{font-size:16px}
label{display:block;margin:10px 0 4px;font-size:13px;color:var(--mut)}input,textarea,select{width:100%;padding:8px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--fg);font:inherit}
textarea{min-height:90px;font-family:ui-monospace,monospace;font-size:13px}
.btn{background:var(--acc);color:#fff;border:0;border-radius:8px;padding:9px 14px;font:inherit;cursor:pointer;margin:6px 6px 0 0}
.btn.sec{background:transparent;color:var(--acc);border:1px solid var(--acc)}
.pill{padding:3px 10px;border-radius:99px;font-size:13px;border:1px solid var(--line)}
.pill.learn{background:var(--acc);color:#fff;border-color:var(--acc)}
.g{display:flex;gap:10px;align-items:center;border-top:1px solid var(--line);padding:8px 0}.g:first-child{border:0}
.g canvas{width:140px;height:44px;flex:none}.g div{flex:1;min-width:0}.mut{color:var(--mut);font-size:13px}
#log{font-family:ui-monospace,monospace;font-size:12px;max-height:220px;overflow:auto;white-space:pre-wrap}
.sp{display:grid;grid-template-columns:repeat(auto-fill,minmax(110px,1fr));gap:10px}.sp figure{margin:0;text-align:center}.sp img{width:100%;aspect-ratio:1;background:var(--bg);border-radius:10px}.sp figcaption{font-size:13px;margin-top:4px}
#log img{width:22px;height:22px;vertical-align:middle;margin-right:6px;background:var(--bg);border-radius:4px}
.ok{color:var(--ok)}.bad{color:var(--bad)}
</style></head><body>
<header><h1>🪄 <span id="name">Baguette</span></h1><span id="modePill" class="pill">…</span></header>
<nav><button data-t="st" class="on">État</button><button data-t="lr">Apprentissage</button><button data-t="cf">Réglages</button><button data-t="up">Mise à jour</button></nav>
<main>
<section id="st" class="on">
 <div class="card grid" id="kv"></div>
 <div class="card"><b>Sorts connus</b><div id="spells" class="sp"><p class="mut">Aucun dessin : lancer <code>python tools/train.py --upload</code>.</p></div></div>
 <div class="card"><b>Événements</b><div id="log" class="mut"></div>
  <button class="btn sec" onclick="testSpell()">Envoyer un sort de test</button>
  <button class="btn sec" onclick="post('/api/sleep',{})">Mettre en veille</button></div>
</section>
<section id="lr">
 <div class="card">
  <label>Geste à enregistrer (libellé)</label><input id="label" placeholder="lumos">
  <p class="mut">Commencez un libellé par « _ » pour les mouvements qui ne sont <i>pas</i> des sorts (ex. <code>_autre</code>) : le modèle apprend aussi à les rejeter.</p>
  <button class="btn" onclick="setMode('learning')">Démarrer l'apprentissage</button>
  <button class="btn sec" onclick="setMode('normal')">Revenir au mode normal</button>
  <button class="btn sec" onclick="download()">Télécharger (<span id="nrec">0</span>)</button>
  <button class="btn sec" onclick="clearRecs()">Vider</button>
 </div>
 <div class="card"><b>Gestes reçus</b><p class="mut">Faites une courte pause, le geste, puis immobilisez la baguette. ✕ retire un geste raté avant le téléchargement. Pour enregistrer directement sur le PC : <code>python tools/collect.py --label lumos</code>.</p><div id="gl"></div></div>
</section>
<section id="cf">
 <div class="card">
  <b>Wi-Fi</b><label>Réseau</label><input id="ssid"><label>Mot de passe</label><input id="pass" type="password">
  <label>Nom (http://nom.local)</label><input id="sname">
  <label>Mot de passe d'administration (protège réglages, modèle et mise à jour ; vide = aucun)</label><input id="adminPass" type="password">
 </div>
 <div class="card">
  <b>Intégrations</b>
  <label>Webhook (POST JSON à chaque sort, ex. http://homeassistant.local:8123/api/webhook/baguette)</label><input id="webhookUrl">
  <label>Sinric Pro : App Key</label><input id="sinricKey"><label>Sinric Pro : App Secret</label><input id="sinricSecret" type="password">
  <label>Sinric Pro : interrupteur « mode apprentissage » (ID d'appareil, optionnel)</label><input id="sinricLearnId">
  <label>Sinric Pro : capteur de contact par sort</label><div id="map"></div>
 </div>
 <div class="card">
  <b>Reconnaissance et veille</b><div class="grid">
  <div><label>Confiance minimale (0-1)</label><input id="threshold" type="number" step="0.05"></div>
  <div><label>Immobile sous (°/s)</label><input id="stillDps" type="number"></div>
  <div><label>Fin du geste après (ms)</label><input id="endStillMs" type="number"></div>
  <div><label>Pause de visée min. (ms)</label><input id="aimMinMs" type="number"></div>
  <div><label>Veille après (min)</label><input id="sleepMin" type="number"></div>
  <div><label>Seuil de réveil (mg)</label><input id="wakeMg" type="number"></div></div>
  <label><input id="ignoreUnaimed" type="checkbox" style="width:auto"> Ignorer les sorts sans pause de visée</label>
 </div>
 <button class="btn" onclick="saveSettings()">Enregistrer et redémarrer</button> <span id="cfmsg"></span>
</section>
<section id="up">
 <div class="card"><b>Modèle de reconnaissance</b><p class="mut" id="minfo"></p>
  <input type="file" id="mfile" accept=".bin"><button class="btn" onclick="upload('/api/model','mfile','mmsg')">Envoyer le modèle</button> <span id="mmsg"></span></div>
 <div class="card"><b>Firmware</b><p class="mut">Fichier <code>firmware/.pio/build/usb/firmware.bin</code>.</p>
  <input type="file" id="ffile" accept=".bin"><button class="btn" onclick="upload('/api/update','ffile','fmsg')">Mettre à jour</button> <span id="fmsg"></span></div>
</section>
</main>
<script>
const $=id=>document.getElementById(id);let st={},recs=[],labels=[],spells={};
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{document.querySelectorAll('nav button,section').forEach(e=>e.classList.remove('on'));b.classList.add('on');$(b.dataset.t).classList.add('on');if(b.dataset.t=='cf')loadSettings()});
function log(t,c,sp){const d=document.createElement('div');if(sp&&spells[sp]){const i=new Image();i.src=spells[sp];d.append(i)}d.append(new Date().toLocaleTimeString()+'  '+t);if(c)d.className=c;$('log').prepend(d)}
async function loadSpells(){try{spells=await (await fetch('/api/spells')).json()}catch(e){return}const k=Object.keys(spells);if(!k.length)return;$('spells').innerHTML='';
 k.forEach(l=>{const f=document.createElement('figure'),i=new Image(),c=document.createElement('figcaption');i.src=spells[l];i.alt=l;c.textContent=l;f.append(i,c);$('spells').append(f)})}
async function post(u,b){const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||r.status);return j}
function kv(k,v){return `<div class="kv"><b>${k}</b><span>${v}</span></div>`}
function render(s){st=s;$('name').textContent=s.name;labels=(s.model&&s.model.labels)||[];
 $('modePill').textContent=s.mode=='learning'?'Apprentissage : '+s.learnLabel:'Normal';$('modePill').className='pill'+(s.mode=='learning'?' learn':'');
 if(!$('label').value)$('label').value=s.learnLabel;const i=s.integrations||{};
 $('kv').innerHTML=kv('Batterie',s.battery?s.battery.toFixed(2)+' V':'—')+kv('Inclinaison',Math.round(s.pitch)+'°')+kv('Veille dans',Math.max(0,Math.round(s.sleepIn/60))+' min')+kv('Modèle',s.model.loaded?labels.filter(l=>l[0]!='_').length+' sorts':'aucun')+kv('Sinric Pro',i.sinric?(i.sinricConnected?'connecté':'déconnecté'):'—')+kv('Webhook',i.webhook?'dernier code '+i.webhookLastCode:'—')+kv('Adresse',s.ip)+kv('Firmware',s.firmware)+(s.lastSpell?kv('Dernier sort',s.lastSpell):'');
 $('minfo').textContent=s.model.loaded?`${labels.join(', ')} — ${s.model.params} paramètres, entraîné ${s.model.trained}`:'Aucun modèle chargé.'}
async function refresh(){try{render(await (await fetch('/api/status')).json())}catch(e){}}
async function setMode(m){try{render(await post('/api/mode',{mode:m,label:$('label').value}))}catch(e){alert(e.message)}}
async function testSpell(){const s=labels.find(l=>l[0]!='_')||'test';try{await post('/api/test',{spell:s});log('Sort de test : '+s,'',s)}catch(e){alert(e.message)}}
function plot(cv,s){const c=cv.getContext('2d'),w=cv.width=280,h=cv.height=88;c.clearRect(0,0,w,h);const cols=['#e57373','#81c784','#64b5f6'];
 for(let k=3;k<6;k++){c.strokeStyle=cols[k-3];c.beginPath();s.forEach((p,i)=>{const x=i/(s.length-1)*w,y=h/2-p[k]/30000*h;i?c.lineTo(x,y):c.moveTo(x,y)});c.stroke()}}
function addGesture(g){recs.push(g);$('nrec').textContent=recs.length;const d=document.createElement('div');d.className='g';const cv=document.createElement('canvas');plot(cv,g.samples);
 const ok=g.prediction==g.label;d.append(cv);const t=document.createElement('div');t.innerHTML=`<b>#${g.id} ${g.label}</b> <span class="mut">${g.samples.length*10} ms${g.aimed?', visée '+Math.round(g.aimPitch)+'°':''}</span><br><span class="${g.prediction?(ok?'ok':'bad'):'mut'}">modèle : ${g.prediction||'—'} ${g.prediction?Math.round(g.confidence*100)+' %':''}</span>`;d.append(t);
 const x=document.createElement('button');x.className='btn sec';x.textContent='✕';x.title='Supprimer ce geste';x.onclick=()=>{recs=recs.filter(r=>r!==g);d.remove();$('nrec').textContent=recs.length};d.append(x);$('gl').prepend(d)}
function clearRecs(){if(recs.length&&!confirm('Supprimer les '+recs.length+' gestes reçus ?'))return;recs=[];$('gl').innerHTML='';$('nrec').textContent=0}
function download(){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(recs)],{type:'application/json'}));a.download='gestes-'+Date.now()+'.json';a.click()}
function ws(){const s=new WebSocket(`ws://${location.hostname}:81/`);s.onmessage=e=>{const m=JSON.parse(e.data);
 if(m.event=='status')render(m.status);else if(m.event=='gesture')addGesture(m);else if(m.event=='mode'){refresh()}
 else if(m.event=='spell')log(`Sort ${m.label} (${Math.round(m.confidence*100)} %)${m.aimed?', '+Math.round(m.pitch)+'°':''}`,'ok',m.label);else if(m.event=='spells')loadSpells();
 else if(m.event=='unknown')log(`Non reconnu (${m.label||'—'} ${Math.round(m.confidence*100)} %)`,'bad');else if(m.event=='ignored')log(`${m.label} ignoré : pas de pause de visée`,'bad')};
 s.onclose=()=>setTimeout(ws,2000)}
async function loadSettings(){const s=await (await fetch('/api/settings')).json();for(const k in s){const e=$(k=='name'?'sname':k);if(!e)continue;if(e.type=='checkbox')e.checked=s[k];else e.value=s[k]}
 const m=s.sinricMap||{};const sp=labels.filter(l=>l[0]!='_');Object.keys(m).forEach(k=>{if(!sp.includes(k))sp.push(k)});
 $('map').innerHTML=sp.length?sp.map(l=>`<label>${l}</label><input data-spell="${l}" value="${m[l]||''}" placeholder="ID du capteur Sinric">`).join(''):'<p class="mut">Chargez un modèle pour associer ses sorts.</p>'}
async function saveSettings(){const b={};['ssid','pass','adminPass','webhookUrl','sinricKey','sinricSecret','sinricLearnId'].forEach(k=>b[k]=$(k).value);b.name=$('sname').value;
 ['threshold','stillDps','endStillMs','aimMinMs','sleepMin','wakeMg'].forEach(k=>b[k]=parseFloat($(k).value));b.ignoreUnaimed=$('ignoreUnaimed').checked;
 b.sinricMap={};document.querySelectorAll('[data-spell]').forEach(e=>{if(e.value.trim())b.sinricMap[e.dataset.spell]=e.value.trim()});
 try{await post('/api/settings',b);$('cfmsg').textContent='Enregistré, redémarrage…';setTimeout(()=>location.reload(),6000)}catch(e){$('cfmsg').textContent=e.message}}
async function upload(u,f,m){const fl=$(f).files[0];if(!fl)return;const fd=new FormData();fd.append('file',fl);$(m).textContent='envoi…';
 const r=await fetch(u,{method:'POST',body:fd});const j=await r.json().catch(()=>({}));$(m).textContent=r.ok?'OK':'Erreur : '+(j.error||r.status);if(r.ok&&j.model)render(j)}
refresh();loadSpells();ws();setInterval(refresh,5000);
</script></body></html>)HTML";
