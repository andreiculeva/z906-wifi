// Small built-in web pages: the control page (http://z906.local/) and the
// Wi-Fi setup page shown in setup mode.
#pragma once
#include <pgmspace.h>

static const char WEB_UI[] PROGMEM = R"HTML(<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z906</title>
<style>
:root{--bg:#111418;--card:#1b2027;--fg:#e8eaed;--mut:#8a939e;--acc:#4fc3f7;--on:#43a047}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,sans-serif;background:var(--bg);color:var(--fg)}
main{max-width:460px;margin:auto;padding:16px}
.card{background:var(--card);border-radius:14px;padding:14px;margin-bottom:12px}
h1{font-size:20px;margin:4px 0 12px}.mut{color:var(--mut);font-size:13px}
button{background:#2a313a;color:var(--fg);border:0;border-radius:10px;padding:10px 12px;font-size:15px}
button.sel{background:var(--acc);color:#000}
#pwr{width:100%;padding:16px;font-size:18px}#pwr.on{background:var(--on)}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.g4{grid-template-columns:repeat(4,1fr)}
.row{display:flex;align-items:center;gap:10px}.row input{flex:1}
input[type=range]{accent-color:var(--acc)}
label{display:block;margin:8px 0 2px}
.sw{display:flex;align-items:center;gap:10px;margin:10px 0}.sw input{width:20px;height:20px;accent-color:var(--acc)}
select{width:100%;padding:10px;margin-top:8px;border-radius:10px;background:#2a313a;color:var(--fg);border:0;font-size:15px}
</style></head><body><main>
<h1>Logitech Z906</h1>
<div class="card"><button id="pwr">Power</button><div class="mut" id="info" style="margin-top:8px">connecting…</div></div>
<div class="card"><label>Volume <b id="vv"></b></label>
<div class="row"><button data-d="-1">−</button><input id="vol" type="range" min="0" max="43"><button data-d="1">+</button><button id="mute">Mute</button></div></div>
<div class="card"><label>Input</label><div class="grid" id="inputs"></div></div>
<div class="card"><label>Effect</label><div class="grid g4" id="effects"></div></div>
<div class="card"><label>Subwoofer <b id="sv"></b></label><input id="sub" type="range" min="0" max="43" style="width:100%">
<label>Center <b id="cv"></b></label><input id="center" type="range" min="0" max="43" style="width:100%">
<label>Rear <b id="rv"></b></label><input id="rear" type="range" min="0" max="43" style="width:100%"></div>
<div class="card"><label>Settings</label><label class="sw"><input type="checkbox" id="sled"> ESP32 light on while in standby</label><label>Auto-off after silence</label><select id="aoff"></select><div class="mut">Only for speakers switched on remotely (Wi-Fi, app, PC).</div></div>
<div class="card"><label>Bluetooth receiver <b id="rs"></b></label><div class="mut">The relay (ESP32 G26) switches the receiver on while the speakers are on and this input is selected.</div><select id="relay"></select></div>
<p class="mut" style="text-align:center"><a href="/update" style="color:#8a939e">Firmware update</a></p>
</main><script>
const IN=["5.1 3.5mm","RCA","Optical 1","Optical 2","Coax","AUX"],FX=[["3d","3D"],["21","2.1"],["41","4.1"],["none","Off"]];
let st=null,drag=0;
const $=id=>document.getElementById(id);
async function api(p){try{st=await (await fetch(p)).json();render()}catch(e){$("info").textContent="bridge not reachable"}}
IN.forEach((n,i)=>{const b=document.createElement("button");b.textContent=n;b.onclick=()=>api("/api/input?value="+(i+1));$("inputs").append(b)});
FX.forEach(([v,n],i)=>{const b=document.createElement("button");b.textContent=n;b.onclick=()=>api("/api/effect?value="+v);$("effects").append(b)});
["Off (never)"].concat(IN.map((n,i)=>"Input "+(i+1)+": "+n)).forEach((n,i)=>{const o=document.createElement("option");o.value=i;o.textContent=n;$("relay").append(o)});
$("relay").onchange=async e=>{try{st=await (await fetch("/api/config?relayInput="+e.target.value,{method:"POST"})).json();render()}catch(x){}};
async function cfg(q){try{st=await (await fetch("/api/config?"+q,{method:"POST"})).json();render()}catch(x){}}
[[0,"Never"],[10,"10 min"],[20,"20 min"],[30,"30 min"],[60,"1 hour"],[120,"2 hours"],[240,"4 hours"]].forEach(([v,n])=>{const o=document.createElement("option");o.value=v;o.textContent=n;$("aoff").append(o)});
$("sled").onchange=e=>cfg("standbyLed="+(e.target.checked?1:0));
$("aoff").onchange=e=>cfg("autoOff="+e.target.value);
$("pwr").onclick=()=>api("/api/power?on=toggle");
$("mute").onclick=()=>api("/api/mute?on="+(st&&st.mute?0:1));
document.querySelectorAll("[data-d]").forEach(b=>b.onclick=()=>api("/api/volume?delta="+b.dataset.d));
function slider(id,url){const e=$(id);e.oninput=()=>{drag=Date.now()};e.onchange=()=>{drag=0;api(url+e.value)}}
slider("vol","/api/volume?value=");slider("sub","/api/level?ch=sub&value=");
slider("center","/api/level?ch=center&value=");slider("rear","/api/level?ch=rear&value=");
function render(){if(!st)return;
 $("pwr").textContent=st.power?"On — tap to switch off":"Off — tap to switch on";$("pwr").className=st.power?"on":"";
 $("info").textContent=(st.amp?"amp ok":"amp not responding")+" · console "+(st.console?"on":"standby")+" · signal: "+st.decode+(st.standbyPending?" · console going to standby":"");
 if(!drag||Date.now()-drag>3000){$("vol").value=st.volume;$("sub").value=st.sub;$("center").value=st.center;$("rear").value=st.rear}
 $("vv").textContent=st.volume;$("sv").textContent=st.sub;$("cv").textContent=st.center;$("rv").textContent=st.rear;
 $("mute").className=st.mute?"sel":"";
 [...$("inputs").children].forEach((b,i)=>b.className=st.input==i+1?"sel":"");
 [...$("effects").children].forEach((b,i)=>b.className=st.effect==i?"sel":"");
 $("sled").checked=st.standbyLed!==false;
 if(document.activeElement!==$("aoff")){const a=$("aoff");if(![...a.options].some(o=>o.value==st.autoOff)){const o=document.createElement("option");o.value=st.autoOff;o.textContent=st.autoOff+" min";a.append(o)}a.value=st.autoOff}
 if(document.activeElement!==$("relay"))$("relay").value=st.relayInput||0;
 $("rs").textContent=st.relayInput?(st.relay?"· on":"· off"):""}
setInterval(()=>api("/api/state"),1500);api("/api/state");
</script></body></html>)HTML";

static const char SETUP_UI[] PROGMEM = R"HTML(<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z906 setup</title>
<style>
:root{--bg:#111418;--card:#1b2027;--fg:#e8eaed;--mut:#8a939e;--acc:#4fc3f7;--err:#ef9a9a;--ok:#81c784}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,sans-serif;background:var(--bg);color:var(--fg)}
main{max-width:460px;margin:auto;padding:16px}h1{font-size:20px}.mut{color:var(--mut);font-size:14px}
.card{background:var(--card);border-radius:14px;padding:14px;margin-bottom:12px}
.net{display:flex;justify-content:space-between;padding:12px 4px;border-bottom:1px solid #2a313a;cursor:pointer}
.net:last-child{border:0}.net.sel{color:var(--acc)}
input,button{width:100%;padding:12px;margin:6px 0;font-size:16px;border-radius:10px;border:1px solid #333;background:#0d1014;color:var(--fg)}
button{background:var(--acc);color:#000;border:0;font-weight:600}button.sec{background:#2a313a;color:var(--fg)}
#msg{min-height:1.4em}.err{color:var(--err)}.ok{color:var(--ok)}
</style></head><body><main>
<h1>Connect your Z906 to Wi-Fi</h1>
<p class="mut">Pick your home network. The Z906 bridge works with 2.4 GHz Wi-Fi only.</p>
<div class="card" id="list"><div class="mut">Searching for networks…</div></div>
<div class="card">
<input id="ssid" placeholder="Network name" autocomplete="off">
<input id="pass" type="password" placeholder="Wi-Fi password">
<label class="mut"><input type="checkbox" id="show" style="width:auto"> show password</label>
<button id="go">Connect</button>
<button class="sec" id="rescan">Search again</button>
<div id="msg" class="mut"></div></div>
</main><script>
const $=id=>document.getElementById(id);
const bars=r=>r>-55?"▂▄▆█":r>-67?"▂▄▆":r>-78?"▂▄":"▂";
async function scan(refresh){
 try{const r=await (await fetch("/api/wifi/scan"+(refresh?"?refresh=1":""))).json();
  if(r.scanning){setTimeout(()=>scan(false),1200);return}
  const l=$("list");l.innerHTML="";
  if(!r.networks.length){l.innerHTML='<div class="mut">No 2.4 GHz networks found.</div>';return}
  r.networks.forEach(n=>{const d=document.createElement("div");d.className="net";
   d.innerHTML="<span></span><span class=mut></span>";d.children[0].textContent=n.ssid;
   d.children[1].textContent=(n.secure?"🔒 ":"")+bars(n.rssi);
   d.onclick=()=>{[...l.children].forEach(c=>c.classList.remove("sel"));d.classList.add("sel");$("ssid").value=n.ssid;$("pass").focus()};
   l.append(d)})
 }catch(e){setTimeout(()=>scan(false),2000)}}
$("rescan").onclick=()=>{$("list").innerHTML='<div class="mut">Searching…</div>';scan(true)};
$("show").onchange=e=>$("pass").type=e.target.checked?"text":"password";
function msg(t,c){$("msg").textContent=t;$("msg").className=c||"mut"}
$("go").onclick=async()=>{
 const ssid=$("ssid").value.trim(),pass=$("pass").value;
 if(!ssid)return msg("Choose a network first.","err");
 $("go").disabled=true;msg("Connecting to "+ssid+"…");
 try{const b=new URLSearchParams({ssid,pass});
  const r=await fetch("/api/provision",{method:"POST",body:b});
  const j=await r.json();if(!r.ok){$("go").disabled=false;return msg(j.error||"Error","err")}
  poll(Date.now())}catch(e){$("go").disabled=false;msg("Lost contact with the Z906. Reconnect to its network and try again.","err")}};
async function poll(t0){
 try{const j=await (await fetch("/api/provision/status")).json();
  if(j.state=="success"){$("go").disabled=false;
   return msg("Connected! Rejoin your home Wi-Fi and open http://"+j.hostname+" or http://"+j.ip+" — or use the Z906 app.","ok")}
  if(j.state=="failed"){$("go").disabled=false;return msg(j.reason,"err")}
 }catch(e){if(Date.now()-t0>40000){$("go").disabled=false;return msg("Lost contact. If the light stops blinking purple, it worked: rejoin your Wi-Fi and open http://z906.local","err")}}
 setTimeout(()=>poll(t0),1000)}
scan(false);
</script></body></html>)HTML";


static const char UPDATE_UI[] PROGMEM = R"HTML(<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z906 firmware update</title>
<style>body{font-family:system-ui,sans-serif;background:#111418;color:#e8eaed;max-width:460px;margin:auto;padding:16px}
input,button{width:100%;padding:12px;margin:8px 0;font-size:16px;border-radius:10px;border:0}
button{background:#4fc3f7;color:#000;font-weight:600}progress{width:100%;height:18px}.mut{color:#8a939e}</style></head><body>
<h2>Firmware update</h2>
<p class="mut">Choose <b>z906_esp32_vX.Y.Z_ota.bin</b> (not the _full file). The speakers keep working; the bridge restarts when done.</p>
<input type="file" id="f" accept=".bin"><button id="go">Upload</button>
<progress id="p" max="100" value="0"></progress><p id="m" class="mut"></p>
<script>
const $=id=>document.getElementById(id);
$("go").onclick=()=>{const f=$("f").files[0];if(!f)return $("m").textContent="Choose a file first.";
 if(/_full/.test(f.name))return $("m").textContent="That is the full image for USB flashing. Use the _ota.bin file.";
 const x=new XMLHttpRequest(),d=new FormData();d.append("firmware",f,f.name);
 x.upload.onprogress=e=>{if(e.lengthComputable)$("p").value=e.loaded/e.total*100};
 x.onload=()=>{let j={};try{j=JSON.parse(x.responseText)}catch(e){}
  $("m").textContent=j.ok?"Done. The bridge is restarting; reopen the app in 15 seconds.":"Failed: "+(j.error||x.status)};
 x.onerror=()=>$("m").textContent="Upload failed (connection lost).";
 $("go").disabled=true;$("m").textContent="Uploading…";x.open("POST","/update");x.send(d)};
</script></body></html>)HTML";
