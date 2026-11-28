"""Eingebettete Weboberfläche – Design wie die übrigen Dashboards:
dunkel, Raster-Hintergrund, Amber/Teal-Akzente, Mono-Schrift für Werte."""

PAGE = r"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="theme-color" content="#0b0e11">
<title>Matter-MQTT-Bridge</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect x='6' y='6' width='20' height='20' transform='rotate(45 16 16)' fill='none' stroke='%23f5a524' stroke-width='3'/%3E%3Crect x='12' y='12' width='8' height='8' transform='rotate(45 16 16)' fill='%23f5a524'/%3E%3C/svg%3E">
<style>
:root{
  --bg:#0b0e11;--bg2:#11161b;--panel:#151b21;--panel2:#1b232b;--line:#26313b;--line2:#33414d;
  --txt:#d9e1e8;--dim:#8796a3;--mute:#5d6b77;
  --amber:#f5a524;--amber2:#ffc463;--teal:#2dd4bf;--teal2:#5eead4;
  --red:#f26d6d;--green:#4ade80;--blue:#60a5fa;--violet:#a78bfa;
  --mono:ui-monospace,"SF Mono","Cascadia Mono",Consolas,"Roboto Mono",monospace;
  --sans:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--txt);font-family:var(--sans);font-size:14px}
body{background-image:linear-gradient(rgba(45,212,191,.025) 1px,transparent 1px),
  linear-gradient(90deg,rgba(45,212,191,.025) 1px,transparent 1px);background-size:32px 32px;min-height:100vh}
a{color:var(--teal);text-decoration:none}
button,input,select{font:inherit;color:var(--txt)}
.top{position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:14px;padding:12px 20px;
  padding-top:max(12px,env(safe-area-inset-top));
  background:rgba(11,14,17,.92);backdrop-filter:blur(8px);border-bottom:1px solid var(--line);flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:12px;min-width:0}
.logo{width:28px;height:28px;border:1.5px solid var(--amber);display:grid;place-items:center;transform:rotate(45deg);flex:none}
.logo i{width:9px;height:9px;background:var(--amber);display:block}
.brand h1{margin:0;font-size:14px;letter-spacing:.18em;text-transform:uppercase;font-weight:600}
.brand .sub{font-family:var(--mono);font-size:11px;color:var(--dim);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ver{font-family:var(--mono);font-size:10px;color:var(--amber);border:1px solid rgba(245,165,36,.4);padding:2px 6px;letter-spacing:.06em}
.chips{display:flex;gap:8px;margin-left:auto;flex-wrap:wrap}
.chip{font-family:var(--mono);font-size:11px;color:var(--dim);border:1px solid var(--line2);padding:4px 9px;display:flex;align-items:center;gap:7px;white-space:nowrap}
.dot{width:8px;height:8px;border-radius:50%;background:var(--mute);flex:none}
.dot.ok{background:var(--green);box-shadow:0 0 8px rgba(74,222,128,.6)}
.dot.err{background:var(--red);box-shadow:0 0 8px rgba(242,109,109,.5)}
.dot.warn{background:var(--amber)}
.tabs{display:flex;gap:2px;overflow-x:auto;scrollbar-width:none;width:100%}
.tabs::-webkit-scrollbar{display:none}
.tab{background:none;border:none;border-bottom:2px solid transparent;color:var(--dim);padding:8px 14px;cursor:pointer;
  font-size:11.5px;letter-spacing:.14em;text-transform:uppercase;white-space:nowrap}
.tab:hover{color:var(--txt)}
.tab.on{color:var(--amber);border-bottom-color:var(--amber)}
main{padding:18px 20px 40px;max-width:1500px;margin:0 auto}
.view{display:none}.view.on{display:block}
.grid{display:grid;gap:14px}
.kpis{grid-template-columns:repeat(auto-fit,minmax(200px,1fr));margin-bottom:14px}
.panel{background:linear-gradient(180deg,var(--panel),var(--bg2));border:1px solid var(--line);position:relative}
.panel::before{content:"";position:absolute;top:-1px;left:-1px;width:10px;height:10px;border-top:1.5px solid var(--amber);border-left:1.5px solid var(--amber)}
.ph{display:flex;align-items:center;gap:10px;padding:11px 14px;border-bottom:1px solid var(--line)}
.ph h2{margin:0;font-size:11px;letter-spacing:.18em;text-transform:uppercase;color:var(--dim);font-weight:600}
.ph .r{margin-left:auto;display:flex;gap:8px;align-items:center}
.pb{padding:14px}
.kpi{padding:13px 15px}
.grid>*{min-width:0}
.kpi .l{font-size:10.5px;letter-spacing:.16em;text-transform:uppercase;color:var(--dim);display:flex;align-items:center;gap:8px}
.kpi .l i{width:6px;height:6px;display:inline-block}
.kpi .v{font-family:var(--mono);font-size:24px;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.kpi .s{font-family:var(--mono);font-size:11px;color:var(--mute);margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.devs{grid-template-columns:repeat(auto-fill,minmax(300px,1fr))}
.dev .ph h2{color:var(--txt);letter-spacing:.08em;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:0 1 auto;min-width:40px}
.dev .ph .r{min-width:0;flex:0 10 auto}
.dev .ph .r .topic{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;word-break:normal}
.dev .meta{font-family:var(--mono);font-size:10.5px;color:var(--mute);padding:8px 14px 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vals{display:grid;grid-template-columns:repeat(auto-fill,minmax(125px,1fr));gap:10px;padding:12px 14px 14px}
.val{border:1px solid var(--line);background:rgba(11,14,17,.5);padding:9px 10px;min-width:0}
.val .l{font-size:9.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--dim);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.val .n{font-family:var(--mono);font-size:22px;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.val .n small{font-size:12px;color:var(--dim);margin-left:3px}
.val svg{display:block;width:100%;height:26px;margin-top:6px}
.val.big{grid-column:span 1}
.c-temperatur .n,.c-raumtemperatur .n{color:var(--amber2)}
.c-luftfeuchte .n{color:var(--teal2)}
.c-batterie .n{color:var(--green)}
.yes{color:var(--green)}.no{color:var(--dim)}
.off{opacity:.45}
.tbl{width:100%;border-collapse:collapse;font-size:12.5px}
.tbl th{text-align:left;font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:var(--dim);font-weight:600;padding:8px 12px;border-bottom:1px solid var(--line);white-space:nowrap}
.tbl td{padding:8px 12px;border-bottom:1px solid rgba(38,49,59,.6);vertical-align:middle}
.tbl td.m{font-family:var(--mono)}
.tbl td.num{font-family:var(--mono);text-align:right;white-space:nowrap}
.tbl tr:hover td{background:rgba(45,212,191,.03)}
.scroll{overflow-x:auto}
.btn{background:var(--bg2);border:1px solid var(--line2);color:var(--dim);padding:7px 13px;cursor:pointer;font-size:11px;letter-spacing:.12em;text-transform:uppercase}
.btn:hover{color:var(--txt);border-color:var(--dim)}
.btn.pri{color:#111;background:var(--amber);border-color:var(--amber);font-weight:600}
.btn.pri:hover{background:var(--amber2)}
.btn.dng{color:var(--red);border-color:rgba(242,109,109,.4)}
.btn.dng:hover{background:rgba(242,109,109,.1)}
.btn:disabled{opacity:.45;cursor:default}
.form{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px 16px}
.f label{display:block;font-size:10.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--dim);margin-bottom:5px}
.f input[type=text],.f input[type=number],.f input[type=password],.f select{width:100%;background:var(--bg2);border:1px solid var(--line2);
  padding:8px 10px;font-family:var(--mono);font-size:13px;outline:none;border-radius:0}
.f input:focus,.f select:focus{border-color:var(--teal)}
.f .h{font-size:11px;color:var(--mute);margin-top:4px}
.f.wide{grid-column:1/-1}
.chk{display:flex;align-items:center;gap:8px;font-size:13px;cursor:pointer;margin-top:22px}
.chk input{accent-color:var(--amber);width:16px;height:16px}
.acts{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:16px}
.msg{font-family:var(--mono);font-size:12px;color:var(--dim)}
.msg.ok{color:var(--green)}.msg.err{color:var(--red)}
.log{font-family:var(--mono);font-size:11.5px;color:var(--dim);max-height:520px;overflow:auto;white-space:pre-wrap;line-height:1.55}
.search{background:var(--bg2);border:1px solid var(--line2);padding:6px 10px;font-family:var(--mono);font-size:12px;width:220px;outline:none}
.topic{color:var(--teal);font-size:11.5px;font-family:var(--mono);word-break:break-all}
.empty{color:var(--mute);font-family:var(--mono);font-size:12px;padding:14px}
.banner{border:1px solid rgba(242,109,109,.4);background:rgba(242,109,109,.07);color:var(--red);padding:10px 14px;
  font-family:var(--mono);font-size:12px;margin-bottom:14px;display:none}
.two{grid-template-columns:minmax(0,1.3fr) minmax(0,1fr)}
.steps{margin:0;padding:0;list-style:none;counter-reset:s}
.steps li{counter-increment:s;position:relative;padding:0 0 14px 40px;line-height:1.5;color:var(--txt)}
.steps li::before{content:counter(s);position:absolute;left:0;top:-1px;width:26px;height:26px;border:1px solid var(--amber);color:var(--amber);
  font-family:var(--mono);font-size:12px;display:grid;place-items:center}
.steps b{color:var(--amber2);font-weight:600}
.code{font-family:var(--mono);font-size:22px;letter-spacing:.12em;text-align:center}
.note{border-left:2px solid var(--teal);padding:8px 12px;background:rgba(45,212,191,.05);font-size:12.5px;color:var(--dim);line-height:1.5;margin-top:6px}
.kv{display:grid;grid-template-columns:auto 1fr;gap:6px 16px;font-size:12.5px}
.kv dt{color:var(--dim);font-size:10.5px;letter-spacing:.12em;text-transform:uppercase;padding-top:2px}
.kv dd{margin:0;font-family:var(--mono);word-break:break-all}
.spin{display:inline-block;width:12px;height:12px;border:2px solid var(--amber);border-right-color:transparent;border-radius:50%;animation:sp 1s linear infinite;vertical-align:-2px;margin-right:6px}
@keyframes sp{to{transform:rotate(360deg)}}
.devedit{margin-bottom:14px}
.devedit .form{grid-template-columns:repeat(auto-fill,minmax(200px,1fr))}
@media (max-width:900px){.two{grid-template-columns:1fr}}
@media (max-width:600px){
  .top{padding:10px 12px}.brand h1{font-size:12px;letter-spacing:.12em}
  .chips{margin-left:0;width:100%}
  main{padding:12px 10px 30px}
  .kpis{grid-template-columns:1fr 1fr;gap:10px}
  .kpi .v{font-size:19px}
  .devs{grid-template-columns:1fr}
  .vals{grid-template-columns:1fr 1fr}
  .val .n{font-size:20px}
  .tab{padding:8px 10px;letter-spacing:.1em}
  .search{width:140px}
}
</style>
</head>
<body>
<header class="top">
  <div class="brand">
    <div class="logo"><i></i></div>
    <div style="min-width:0">
      <h1>Matter-MQTT-Bridge</h1>
      <div class="sub" id="sub">Matter → MQTT</div>
    </div>
    <span class="ver">v__VERSION__</span>
  </div>
  <div class="chips">
    <span class="chip"><span class="dot" id="dM"></span>Matter</span>
    <span class="chip"><span class="dot" id="dQ"></span>MQTT</span>
  </div>
  <nav class="tabs">
    <button class="tab on" data-v="ov">Übersicht</button>
    <button class="tab" data-v="val">Werte</button>
    <button class="tab" data-v="dev">Geräte</button>
    <button class="tab" data-v="pair">Koppeln</button>
    <button class="tab" data-v="set">Einstellungen</button>
    <button class="tab" data-v="log">Protokoll</button>
  </nav>
</header>
<main>
<div class="banner" id="banner"></div>

<!-- ================= Übersicht ================= -->
<section class="view on" id="v-ov">
  <div class="grid kpis">
    <div class="panel kpi"><div class="l"><i style="background:var(--amber)"></i>Matter Server</div><div class="v" id="kM">–</div><div class="s" id="kMs"></div></div>
    <div class="panel kpi"><div class="l"><i style="background:var(--teal)"></i>MQTT-Broker</div><div class="v" id="kQ">–</div><div class="s" id="kQs"></div></div>
    <div class="panel kpi"><div class="l"><i style="background:var(--green)"></i>Geräte</div><div class="v" id="kD">–</div><div class="s" id="kDs"></div></div>
    <div class="panel kpi"><div class="l"><i style="background:var(--violet)"></i>Gesendet</div><div class="v" id="kS">–</div><div class="s" id="kSs"></div></div>
  </div>
  <div class="grid devs" id="devs"></div>
</section>

<!-- ================= Werte ================= -->
<section class="view" id="v-val">
  <div class="panel">
    <div class="ph"><h2>Alle Messwerte und MQTT-Topics</h2>
      <div class="r"><input class="search" id="q" placeholder="Filter …"><button class="btn" onclick="republish()">Erneut senden</button></div></div>
    <div class="scroll"><table class="tbl" id="valtbl"></table></div>
  </div>
  <div class="msg" id="repMsg" style="margin-top:10px"></div>
</section>

<!-- ================= Geräte ================= -->
<section class="view" id="v-dev">
  <div class="note" style="margin:0 0 14px">Apple Home gibt Namen und Räume nicht an andere Matter-Steuerungen weiter. Vergib hier deshalb eigene Namen – daraus entsteht das MQTT-Topic. Ein leeres Topic-Feld bedeutet: automatisch aus dem Namen.</div>
  <div id="devlist"></div>
</section>

<!-- ================= Koppeln ================= -->
<section class="view" id="v-pair">
  <div class="grid two">
    <div class="panel">
      <div class="ph"><h2>Gerät aus Apple Home hinzufügen (Multi-Admin)</h2></div>
      <div class="pb">
        <ol class="steps">
          <li>Home-App öffnen, den Sensor lange antippen und unten <b>Geräteeinstellungen</b> wählen.</li>
          <li>Ganz nach unten scrollen und <b>Kopplungsmodus aktivieren</b> antippen. Die Home-App zeigt einen <b>Kopplungscode</b> (11 Ziffern). Er ist etwa 15 Minuten gültig.</li>
          <li>Den Code unten eintragen und <b>Koppeln</b> drücken. Das Gerät bleibt dabei in Apple Home – es bekommt nur eine zweite Steuerung dazu.</li>
          <li>Nach der Kopplung erscheint das Gerät unter <b>Geräte</b>. Dort einen Namen vergeben, dann gehen die Werte per MQTT raus.</li>
        </ol>
        <div class="form" style="margin-top:6px">
          <div class="f wide"><label>Kopplungscode</label><input type="text" id="pcode" class="code" placeholder="1234-567-8901" autocomplete="off" inputmode="numeric"></div>
          <label class="chk f wide" style="margin-top:0"><input type="checkbox" id="pnet" checked>Gerät ist bereits im Netzwerk (normal bei Multi-Admin)</label>
        </div>
        <div class="acts"><button class="btn pri" id="pbtn" onclick="commission()">Koppeln</button><span class="msg" id="pmsg"></span></div>
        <div class="note">Thread-Sensoren (die meisten batteriebetriebenen) erreicht der Matter Server über den HomePod bzw. das Apple TV als Thread-Border-Router. Dafür muss der Rechner mit dem Matter Server im selben Netz hängen und <b style="color:var(--txt)">IPv6</b> aktiv haben. Schlägt die Kopplung mit Zeitüberschreitung fehl, liegt es fast immer daran.</div>
      </div>
    </div>
    <div class="panel">
      <div class="ph"><h2>Matter Server</h2><div class="r"><span class="dot" id="dM2"></span></div></div>
      <div class="pb"><dl class="kv" id="srvinfo"></dl></div>
    </div>
  </div>
</section>

<!-- ================= Einstellungen ================= -->
<section class="view" id="v-set">
  <div class="grid" style="gap:14px">
    <div class="panel"><div class="ph"><h2>Matter Server</h2></div><div class="pb">
      <div class="form">
        <div class="f wide"><label>WebSocket-Adresse</label><input type="text" id="sUrl" placeholder="ws://192.168.200.20:5580/ws"><div class="h">Adresse des Matter Servers (Open Home Foundation, matter.js-Version oder älterer python-matter-server). Standard-Port 5580, Pfad /ws. Eine Docker-Vorlage liegt im Ordner matter-server.</div></div>
      </div>
      <div class="acts"><button class="btn" onclick="testMatter()">Verbindung testen</button><span class="msg" id="tMsg"></span></div>
    </div></div>
    <div class="panel"><div class="ph"><h2>MQTT-Broker</h2></div><div class="pb">
      <div class="form">
        <div class="f"><label>Broker-Adresse</label><input type="text" id="sHost" placeholder="192.168.200.10"></div>
        <div class="f"><label>Port</label><input type="number" id="sPort" min="1" max="65535"></div>
        <div class="f"><label>Benutzer</label><input type="text" id="sUser" autocomplete="off"></div>
        <div class="f"><label>Passwort</label><input type="password" id="sPass" autocomplete="new-password"><div class="h" id="sPassH"></div></div>
        <div class="f"><label>Client-ID</label><input type="text" id="sCid"></div>
        <label class="chk f"><input type="checkbox" id="sTls">TLS verwenden</label>
      </div>
    </div></div>
    <div class="panel"><div class="ph"><h2>Topics</h2></div><div class="pb">
      <div class="form">
        <div class="f"><label>Basis-Topic</label><input type="text" id="sBase"></div>
        <div class="f"><label>Ja/Nein-Werte als</label><select id="sBool"></select></div>
        <div class="f"><label>Alle Werte erneut senden alle</label><input type="number" id="sRep" min="0" max="86400"><div class="h">Sekunden, 0 = nur bei Änderung</div></div>
        <label class="chk f"><input type="checkbox" id="sRet">Retain (Broker merkt sich letzten Wert)</label>
        <label class="chk f"><input type="checkbox" id="sJson">Zusätzlich JSON-Topic je Gerät</label>
        <div class="f wide"><label>Aufbau</label><div class="topic" id="sPrev"></div></div>
      </div>
    </div></div>
    <div class="panel"><div class="ph"><h2>Webseite</h2></div><div class="pb">
      <div class="form">
        <div class="f"><label>Port</label><input type="number" id="sWeb" min="1" max="65535"><div class="h">Nach dem Speichern wird automatisch auf den neuen Port umgeleitet.</div></div>
      </div>
    </div></div>
  </div>
  <div class="acts"><button class="btn pri" onclick="saveSettings()">Speichern</button><span class="msg" id="sMsg"></span></div>
</section>

<!-- ================= Protokoll ================= -->
<section class="view" id="v-log">
  <div class="panel"><div class="ph"><h2>Protokoll</h2></div><div class="pb"><div class="log" id="log"></div></div></div>
</section>
</main>

<script>
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let D=null,view='ov',devSig='',settingsLoaded=false;

document.querySelectorAll('.tab').forEach(t=>t.onclick=()=>{
  document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('on',x===t));
  view=t.dataset.v;
  document.querySelectorAll('.view').forEach(v=>v.classList.toggle('on',v.id==='v-'+view));
  if(view==='set')loadSettings();
  if(view==='dev')devSig='';
  render();
});

async function api(path,body){
  const o=body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)};
  const r=await fetch(path,o);
  let j={};try{j=await r.json()}catch(e){}
  if(!r.ok&&j.ok===undefined)j={ok:false,error:'HTTP '+r.status};
  return j;
}
function setMsg(el,ok,txt){el.className='msg '+(ok?'ok':'err');el.textContent=txt}

function fmtVal(v){
  if(v.value===null||v.value===undefined)return '<span class="no">–</span>';
  if(v.kind==='bool'){
    const yes={kontakt:'geschlossen',wasser:'Wasser!',regen:'Regen',anwesenheit:'erkannt',schalter:'an'}[v.key.replace(/_\d+$/,'')]||'ja';
    const no={kontakt:'offen',wasser:'trocken',regen:'trocken',anwesenheit:'frei',schalter:'aus'}[v.key.replace(/_\d+$/,'')]||'nein';
    return v.value?'<span class="yes">'+yes+'</span>':'<span class="no">'+no+'</span>';
  }
  if(v.kind==='text')return esc(v.value);
  let n=v.value;
  if(typeof n==='number')n=n.toLocaleString('de-DE',{maximumFractionDigits:Math.abs(n)>=1000?1:3});
  return esc(n)+(v.unit?'<small>'+esc(v.unit)+'</small>':'');
}
function spark(h,color){
  if(!h||h.length<2)return '';
  const W=120,H=26;let mn=Math.min(...h),mx=Math.max(...h);
  if(mx-mn<1e-9){mn-=1;mx+=1}
  const pts=h.map((y,i)=>(i/(h.length-1)*W).toFixed(1)+','+(H-2-(y-mn)/(mx-mn)*(H-4)).toFixed(1)).join(' ');
  return '<svg viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="none"><polyline points="'+pts+'" fill="none" stroke="'+color+'" stroke-width="1.4" vector-effect="non-scaling-stroke"/></svg>';
}
const COL={temperatur:'#ffc463',raumtemperatur:'#ffc463',luftfeuchte:'#5eead4',batterie:'#4ade80'};
function dur(s){const d=Math.floor(s/86400),h=Math.floor(s%86400/3600),m=Math.floor(s%3600/60);return d?d+' d '+h+' h':h?h+' h '+m+' min':m+' min'}

function render(){
  if(!D)return;
  const M=D.matter,Q=D.mqtt;
  $('sub').textContent='Matter → MQTT · '+D.base_topic+'/…';
  const mOk=M.listening,qOk=Q.connected;
  $('dM').className=$('dM2').className='dot '+(mOk?'ok':(M.connected?'warn':'err'));
  $('dQ').className='dot '+(qOk?'ok':(Q.host?'err':''));
  let ban=[];
  if(!mOk&&M.error)ban.push('Matter Server: '+M.error);
  if(!qOk&&Q.error)ban.push('MQTT: '+Q.error);
  $('banner').style.display=ban.length?'block':'none';$('banner').textContent=ban.join('  ·  ');

  if(view==='ov'){
    $('kM').textContent=mOk?'verbunden':(M.connected?'startet …':'getrennt');
    $('kMs').textContent=M.url||'nicht eingetragen';
    $('kQ').textContent=qOk?'verbunden':(Q.host?'getrennt':'nicht eingerichtet');
    $('kQs').textContent=Q.host?(Q.host+':'+Q.port):'unter Einstellungen eintragen';
    const on=D.devices.filter(d=>d.available).length;
    $('kD').textContent=on+' / '+D.devices.length;
    $('kDs').textContent=D.devices.reduce((a,d)=>a+d.values.length,0)+' Messwerte';
    $('kS').textContent=Q.sent.toLocaleString('de-DE');
    $('kSs').textContent='Nachrichten · läuft seit '+dur(D.uptime);
    if(!D.devices.length){
      $('devs').innerHTML='<div class="panel empty">Noch keine Geräte. '+(mOk?'Unter „Koppeln“ einen Sensor aus Apple Home hinzufügen.':'Zuerst unter „Einstellungen“ die Adresse des Matter Servers eintragen.')+'</div>';
    }else{
      $('devs').innerHTML=D.devices.map(d=>{
        const vals=d.values.length?d.values.map(v=>'<div class="val c-'+esc(v.key.replace(/_\d+$/,''))+'"><div class="l">'+esc(v.label)+'</div><div class="n">'+fmtVal(v)+'</div>'+
          (v.kind==='num'?spark(v.hist,COL[v.key.replace(/_\d+$/,'')]||'#8796a3'):'')+'</div>').join('')
          :'<div class="empty" style="padding:0">Keine bekannten Messwerte</div>';
        return '<div class="panel dev'+(d.enabled?'':' off')+'"><div class="ph"><span class="dot '+(d.available?'ok':'err')+'"></span><h2>'+esc(d.name)+'</h2>'+
          '<div class="r"><span class="topic">'+esc(D.base_topic+'/'+d.topic)+'</span></div></div>'+
          '<div class="meta">'+esc([d.vendor,d.product].filter(Boolean).join(' · ')||'Knoten '+d.node_id)+(d.enabled?'':' · MQTT aus')+'</div>'+
          '<div class="vals">'+vals+'</div></div>';
      }).join('');
    }
  }
  if(view==='val'){
    const q=$('q').value.toLowerCase();
    let rows=[];
    D.devices.forEach(d=>d.values.forEach(v=>{
      const s=(d.name+' '+v.label+' '+v.topic).toLowerCase();
      if(q&&!s.includes(q))return;
      rows.push('<tr class="'+(d.enabled?'':'off')+'"><td>'+esc(d.name)+'</td><td>'+esc(v.label)+'</td><td class="num">'+fmtVal(v)+'</td><td><span class="topic">'+esc(v.topic)+'</span></td><td class="m">'+esc(v.payload)+'</td><td class="m" style="color:var(--mute)">'+esc(v.path)+'</td></tr>');
    }));
    $('valtbl').innerHTML='<tr><th>Gerät</th><th>Messwert</th><th style="text-align:right">Wert</th><th>MQTT-Topic</th><th>Payload</th><th>Matter-Pfad</th></tr>'+
      (rows.join('')||'<tr><td colspan="6" class="empty">Keine Werte</td></tr>');
  }
  if(view==='dev'){
    const sig=JSON.stringify(D.devices.map(d=>[d.id,d.name,d.topic,d.enabled,d.available,d.info&&d.info.sw]));
    const focused=document.activeElement&&document.activeElement.closest&&document.activeElement.closest('#devlist');
    if(sig!==devSig&&!focused){
      devSig=sig;
      $('devlist').innerHTML=D.devices.length?D.devices.map(d=>{
        const i=d.info||{};
        const net=i.thread?'Thread':(i.wifi?'WLAN':'Ethernet/sonstiges');
        return '<div class="panel devedit"><div class="ph"><span class="dot '+(d.available?'ok':'err')+'"></span><h2 style="color:var(--txt)">'+esc(d.name)+'</h2>'+
        '<div class="r"><span class="msg" id="m-'+esc(d.id)+'"></span></div></div><div class="pb">'+
        '<div class="form">'+
        '<div class="f"><label>Name</label><input type="text" id="n-'+esc(d.id)+'" value="'+esc(d.name)+'" placeholder="'+esc(d.name_auto)+'"></div>'+
        '<div class="f"><label>Topic unter '+esc(D.base_topic)+'/</label><input type="text" id="t-'+esc(d.id)+'" value="'+esc(d.topic)+'"></div>'+
        '<label class="chk f"><input type="checkbox" id="e-'+esc(d.id)+'"'+(d.enabled?' checked':'')+'>Per MQTT senden</label>'+
        '</div>'+
        '<dl class="kv" style="margin-top:14px">'+
        '<dt>Knoten</dt><dd>'+d.node_id+(d.endpoint?' · Endpunkt '+d.endpoint+' (hinter Bridge)':'')+'</dd>'+
        '<dt>Hersteller</dt><dd>'+esc(d.vendor||'–')+'</dd><dt>Produkt</dt><dd>'+esc(d.product||'–')+'</dd>'+
        '<dt>Firmware</dt><dd>'+esc(i.sw||'–')+'</dd><dt>Seriennr.</dt><dd>'+esc(i.serial||'–')+'</dd>'+
        '<dt>Netzwerk</dt><dd>'+net+'</dd><dt>Messwerte</dt><dd>'+(d.values.map(v=>esc(v.key)).join(', ')||'–')+'</dd></dl>'+
        '<div class="acts"><button class="btn pri" onclick="saveDev(\''+esc(d.id)+'\')">Speichern</button>'+
        '<button class="btn" onclick="interview('+d.node_id+',\''+esc(d.id)+'\')">Neu einlesen</button>'+
        '<button class="btn dng" onclick="removeNode('+d.node_id+',\''+esc(d.name)+'\')">Aus Bridge entfernen</button></div>'+
        '</div></div>';
      }).join(''):'<div class="panel empty">Noch keine Geräte gekoppelt.</div>';
    }
  }
  if(view==='pair'){
    const c=D.commission;
    $('pbtn').disabled=c.busy||!mOk;
    if(c.busy)$('pmsg').innerHTML='<span class="spin"></span>'+esc(c.msg);
    else if(c.msg){$('pmsg').className='msg '+(c.ok?'ok':'err');$('pmsg').textContent=c.msg}
    else{$('pmsg').className='msg';$('pmsg').textContent=mOk?'':'Matter Server nicht verbunden'}
    const yn=v=>v===true?'ja':v===false?'nein':'–';
    $('srvinfo').innerHTML='<dt>Status</dt><dd>'+(mOk?'verbunden':(M.error?esc(M.error):'getrennt'))+'</dd>'+
      '<dt>Adresse</dt><dd>'+esc(M.url||'–')+'</dd>'+
      '<dt>Fabric-ID</dt><dd>'+esc(M.compressed_fabric_id??M.fabric_id??'–')+'</dd>'+
      '<dt>SDK</dt><dd>'+esc(M.sdk_version||'–')+'</dd><dt>Schema</dt><dd>'+esc(M.schema_version??'–')+'</dd>'+
      '<dt>Knoten</dt><dd>'+M.nodes+'</dd><dt>Ereignisse</dt><dd>'+M.events.toLocaleString('de-DE')+'</dd>'+
      '<dt>Thread-Daten</dt><dd>'+yn(M.thread_set)+'</dd><dt>WLAN-Daten</dt><dd>'+yn(M.wifi_set)+'</dd><dt>Bluetooth</dt><dd>'+yn(M.bluetooth)+'</dd>';
  }
  if(view==='log'){
    const el=$('log'),bottom=el.scrollTop+el.clientHeight>=el.scrollHeight-20;
    el.textContent=D.log.join('\n')||'–';
    if(bottom)el.scrollTop=el.scrollHeight;
  }
}

async function tick(){
  try{D=await api('/api/data');render()}catch(e){
    $('banner').style.display='block';$('banner').textContent='Keine Verbindung zum Programm';
    $('dM').className=$('dQ').className='dot err';
  }
}
$('q').oninput=render;

async function republish(){const r=await api('/api/republish',{});setMsg($('repMsg'),r.ok,r.ok?'Alle Werte wurden erneut gesendet':r.error)}
async function commission(){
  const r=await api('/api/commission',{code:$('pcode').value,network_only:$('pnet').checked});
  if(!r.ok)setMsg($('pmsg'),false,r.error);else{$('pcode').value='';tick()}
}
async function saveDev(id){
  const r=await api('/api/device',{id,name:$('n-'+id).value,topic:$('t-'+id).value,enabled:$('e-'+id).checked});
  document.activeElement.blur();devSig='';await tick();
  const m=$('m-'+id);if(m)setMsg(m,r.ok,r.ok?'gespeichert':r.error);
}
async function interview(nid,id){
  const m=$('m-'+id);if(m){m.className='msg';m.innerHTML='<span class="spin"></span>lese ein …'}
  const r=await api('/api/interview',{node_id:nid});
  if(m)setMsg(m,r.ok,r.ok?'neu eingelesen':r.error);
}
async function removeNode(nid,name){
  if(!confirm('„'+name+'“ aus dieser Bridge entfernen?\n\nIn Apple Home bleibt das Gerät erhalten. Die MQTT-Topics werden gelöscht.'))return;
  const r=await api('/api/remove',{node_id:nid});
  if(!r.ok)alert(r.error);devSig='';tick();
}

function preview(){
  const b=$('sBase').value.trim().replace(/^\/+|\/+$/g,'')||'matter';
  $('sPrev').innerHTML=esc(b)+'/&lt;gerät&gt;/temperatur → 21.4<br>'+esc(b)+'/&lt;gerät&gt;/luftfeuchte → 48.2<br>'+esc(b)+'/&lt;gerät&gt;/verfuegbar → online<br>'+
    ($('sJson').checked?esc(b)+'/&lt;gerät&gt;/json → {"name":…,"temperatur":21.4,…}<br>':'')+esc(b)+'/status → online / offline';
}
['sBase','sJson'].forEach(i=>$(i).addEventListener('input',preview));$('sJson').addEventListener('change',preview);
async function loadSettings(){
  if(settingsLoaded)return;
  const s=await api('/api/settings');
  $('sUrl').value=s.matter.url;$('sHost').value=s.mqtt.host;$('sPort').value=s.mqtt.port;$('sUser').value=s.mqtt.user;
  $('sPass').value='';$('sPassH').textContent=s.mqtt.has_password?'Gespeichert – leer lassen, um es zu behalten':'';
  $('sCid').value=s.mqtt.client_id;$('sTls').checked=s.mqtt.tls;$('sBase').value=s.mqtt.base_topic;
  $('sBool').innerHTML=s.bool_formats.map(f=>'<option'+(f===s.mqtt.bool_format?' selected':'')+'>'+esc(f)+'</option>').join('');
  $('sRep').value=s.mqtt.republish_s;$('sRet').checked=s.mqtt.retain;$('sJson').checked=s.mqtt.json_topic;$('sWeb').value=s.web.port;
  settingsLoaded=true;preview();
}
async function testMatter(){
  $('tMsg').className='msg';$('tMsg').innerHTML='<span class="spin"></span>teste …';
  const r=await api('/api/test_matter',{url:$('sUrl').value.trim()});
  setMsg($('tMsg'),r.ok,r.ok?r.msg:r.error);
}
async function saveSettings(){
  const pw=$('sPass').value;
  const body={matter:{url:$('sUrl').value.trim()},
    mqtt:{host:$('sHost').value.trim(),port:$('sPort').value,user:$('sUser').value,password:pw,password_changed:pw!=='',
      client_id:$('sCid').value.trim(),tls:$('sTls').checked,base_topic:$('sBase').value.trim(),bool_format:$('sBool').value,
      republish_s:$('sRep').value,retain:$('sRet').checked,json_topic:$('sJson').checked},
    web:{port:$('sWeb').value}};
  const r=await api('/api/settings',body);
  if(!r.ok)return setMsg($('sMsg'),false,r.error);
  setMsg($('sMsg'),true,'Gespeichert');
  settingsLoaded=false;
  if(r.port_changed){
    setMsg($('sMsg'),true,'Gespeichert – wechsle auf Port '+r.port+' …');
    setTimeout(()=>{location.href=location.protocol+'//'+location.hostname+':'+r.port+'/'},800);
  }else loadSettings();
}

tick();setInterval(tick,2000);
</script>
</body>
</html>
"""
