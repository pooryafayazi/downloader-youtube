# downloader\ui.py
from django.http import HttpResponse

HTML = r"""
<!doctype html>
<html lang="fa" dir="rtl">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>YouTube Downloader (Local)</title>
  <style>
    body{font-family:Tahoma, Arial; max-width:900px; margin:24px auto; padding:0 12px;}
    label{display:block; margin-top:12px;}
    input, select, button{width:100%; padding:10px; margin-top:6px;}
    .row{display:grid; grid-template-columns:1fr 1fr; gap:12px;}
    .bar{height:16px; background:#eee; border-radius:10px; overflow:hidden; margin-top:12px;}
    .bar > div{height:100%; width:0%; background:#4caf50;}
    pre{background:#111; color:#0f0; padding:12px; border-radius:8px; overflow:auto;}
    .hint{font-size:12px; opacity:.8}
  </style>
</head>
<body>
  <h2>دانلودر یوتیوب (لوکال)</h2>

  <label>لینک ویدیو</label>
  <input id="url" placeholder="https://www.youtube.com/watch?v=..." />

  <div class="row">
    <div>
      <label>پریست کیفیت</label>
      <select id="preset">
        <option value="1080">تا 1080 (پیشنهادی)</option>
        <option value="720">تا 720</option>
        <option value="best">بهترین ممکن</option>
        <option value="audio">فقط صدا</option>
        <option value="custom">سفارشی (format id)</option>
      </select>
      <div class="hint">اگر سفارشی انتخاب کردی، مثل: 137+251 یا bv*+ba/b</div>
    </div>
    <div>
      <label>فرمت سفارشی</label>
      <input id="custom_format" placeholder='مثال: 137+251' />
    </div>
  </div>

  <label>نام خروجی (اختیاری، بدون پسوند)</label>
  <input id="output_name" placeholder="مثال: آموزش-قسمت-13" />

  <button id="go">شروع دانلود</button>
  <div class="row">
  <button id="pauseBtn" disabled>⏸️ پاز</button>
  <button id="resumeBtn" disabled>▶️ ادامه</button>
</div>
<button id="stopBtn" disabled>⛔ استاپ</button>
  <div class="bar"><div id="fill"></div></div>
  <div id="status" class="hint"></div>
  <div id="link"></div>

  <h3>لاگ</h3>
  <pre id="log"></pre>

<script>
const pauseBtn = document.getElementById("pauseBtn");
const resumeBtn = document.getElementById("resumeBtn");
const stopBtn = document.getElementById("stopBtn");

let currentJobId = null;

async function postAction(path){
  const res = await fetch(path, {method:"POST"});
  if(!res.ok){
    const t = await res.text();
    throw new Error(t);
  }
  return await res.json();
}
async function probeUrl(url){
  const res = await fetch(`/api/probe/?url=${encodeURIComponent(url)}`);
  if(!res.ok){
    const t = await res.text();
    throw new Error(t);
  }
  return await res.json();
}

function humanSize(bytes){
  if(!bytes) return "";
  const units = ["B","KB","MB","GB"];
  let i=0, n=bytes;
  while(n>1024 && i<units.length-1){ n/=1024; i++; }
  return `${n.toFixed(1)} ${units[i]}`;
}

const logEl = document.getElementById("log");
const statusEl = document.getElementById("status");
const fill = document.getElementById("fill");
const linkEl = document.getElementById("link");

function log(msg){
  logEl.textContent += msg + "\\n";
  logEl.scrollTop = logEl.scrollHeight;
}

const urlInput = document.getElementById("url");
const presetSel = document.getElementById("preset");
const customInput = document.getElementById("custom_format");
const outInput = document.getElementById("output_name");

let lastProbed = "";

urlInput.addEventListener("change", async () => {
  const url = urlInput.value.trim();
  if(!url || url === lastProbed) return;

  log("Probing formats...");
  try{
    const data = await probeUrl(url);
    lastProbed = url;

    if(!outInput.value.trim()){
      outInput.value = data.safe_title || "";
    }

    presetSel.innerHTML = "";
    if (data.best_pairs && data.best_pairs.length){
      for(const p of data.best_pairs){
        const opt = document.createElement("option");
        opt.value = `PAIR:${p.selector}`; 
        opt.textContent = p.label + ` (${p.selector})`;
        presetSel.appendChild(opt);
      }
      const sep0 = document.createElement("option");
      sep0.disabled = true;
      sep0.textContent = "──────── پیشنهادهای خودکار ────────";
      presetSel.appendChild(sep0);
    }
    for(const r of data.recommended){
      const opt = document.createElement("option");
      opt.value = `SEL:${r.selector}`;    
      opt.textContent = r.label;
      presetSel.appendChild(opt);
    }

    const sep = document.createElement("option");
    sep.disabled = true;
    sep.textContent = "──────── فرمت‌های دقیق (ID) ────────";
    presetSel.appendChild(sep);

    
    for(const f of data.formats){
      const labelParts = [];
      if(f.height) labelParts.push(`${f.height}p`);
      if(f.fps) labelParts.push(`${f.fps}fps`);
      if(f.ext) labelParts.push(f.ext);
      if(f.filesize) labelParts.push(humanSize(f.filesize));
      const label = `${f.id} — ${labelParts.join(" | ")}`.trim();

      const opt = document.createElement("option");
      opt.value = `ID:${f.id}`;   
      opt.textContent = label;
      presetSel.appendChild(opt);
    }

    log(`Title: ${data.title}`);

  }catch(e){
    log("Probe error: " + e.message);
  }
});

document.getElementById("go").onclick = async () => {
  logEl.textContent = "";
  linkEl.innerHTML = "";
  fill.style.width = "0%";

  const url = urlInput.value.trim();
  if(!url){ alert("لینک را وارد کن"); return; }

  const sel = presetSel.value;              
  let format_selector = "";
  let custom_format = "";

  
  if(sel.startsWith("PAIR:")){
    custom_format = sel.slice(5);
  } else if(sel.startsWith("SEL:")){
    format_selector = sel.slice(4);
  } else if(sel.startsWith("ID:")){
    custom_format = sel.slice(3);
  } else {
    format_selector = sel;
  }

  const output_name = outInput.value.trim();

  const res = await fetch("/api/jobs/", {
    method:"POST",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify({url, format_selector, custom_format, output_name})
  });

  if(!res.ok){
    const t = await res.text();
    log("API error: " + t);
    return;
  }

  const data = await res.json();
  const jobId = data.job_id;
  log("Job created: " + jobId);

  currentJobId = jobId;
  pauseBtn.disabled = false;
  stopBtn.disabled = false;
  resumeBtn.disabled = true;


  pauseBtn.onclick = async () => {
  if(!currentJobId) return;
  try{
    await postAction(`/api/jobs/${currentJobId}/pause/`);
    log("Paused");
    pauseBtn.disabled = true;
    resumeBtn.disabled = false;
  }catch(e){
    log("Pause error: " + e.message);
  }
};

resumeBtn.onclick = async () => {
  if(!currentJobId) return;
  try{
    await postAction(`/api/jobs/${currentJobId}/resume/`);
    log("Resumed");
    pauseBtn.disabled = false;
    resumeBtn.disabled = true;
  }catch(e){
    log("Resume error: " + e.message);
  }
};

stopBtn.onclick = async () => {
  if(!currentJobId) return;
  try{
    await postAction(`/api/jobs/${currentJobId}/stop/`);
    log("Stopping...");
    pauseBtn.disabled = true;
    resumeBtn.disabled = true;
    stopBtn.disabled = true;
  }catch(e){
    log("Stop error: " + e.message);
  }
};
  const wsProto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${wsProto}://${location.host}/ws/jobs/${jobId}/`);

  ws.onmessage = (ev) => {
    const d = JSON.parse(ev.data);
    if(d.progress != null){
      fill.style.width = d.progress + "%";
    }
    if(d.status){
      statusEl.textContent = `Status: ${d.status} | Progress: ${d.progress ?? ""}`;
    }
    if(d.error){
      log("ERROR: " + d.error);
    }
    if(d.title){
      log("Title: " + d.title);
    }
    if(d.speed || d.eta){
      log(`speed=${d.speed ?? ""} eta=${d.eta ?? ""}`);
    }
    if(d.status === "done"){
      linkEl.innerHTML = `<p><a href="/api/jobs/${jobId}/file/" target="_blank">دانلود فایل خروجی</a></p>`;
      log("DONE ✅");
      ws.close();
    }
    if(d.status === "paused"){
  pauseBtn.disabled = true;
  resumeBtn.disabled = false;
}
if(d.status === "running"){
  if(currentJobId){
    pauseBtn.disabled = false;
    stopBtn.disabled = false;
  }
}
if(d.status === "cancelled" || d.status === "failed" || d.status === "done"){
  pauseBtn.disabled = true;
  resumeBtn.disabled = true;
  stopBtn.disabled = true;
  currentJobId = null;
}
  };

  ws.onopen = () => log("WS connected");
  ws.onerror = () => log("WS error");
  ws.onclose = () => log("WS closed");
};

</script>
</body>
</html>
"""


def index_view(request):
    return HttpResponse(HTML)
