"""Web dashboard and API for the always-on agent harness."""
import json
from datetime import datetime, timedelta
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from harness.db import (
    init_db, Inbox, Outbox, Timers, Approvals, Memory, Conversations
)
from harness.worker import start_worker_thread
from harness.agent import process_message

app = FastAPI(title="Neural Agent Harness")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()
    start_worker_thread()


# ── Chat ──────────────────────────────────────────────────────────────
@app.post("/api/chat")
async def chat(request: Request):
    body = await request.json()
    content = body.get("message", "")
    Conversations.add("user", content)
    Inbox.push("web", "user", content)

    import time
    time.sleep(0.3)

    response = process_message(content)
    Conversations.add("assistant", response)
    return {"response": response}


@app.get("/api/conversations")
async def get_conversations():
    return Conversations.recent(100)


# ── Inbox / Outbox ────────────────────────────────────────────────────
@app.get("/api/inbox")
async def get_inbox():
    return Inbox.all()


@app.get("/api/outbox")
async def get_outbox():
    return Outbox.all()


# ── Timers ────────────────────────────────────────────────────────────
@app.get("/api/timers")
async def get_timers():
    return Timers.all()


@app.post("/api/timers")
async def create_timer(request: Request):
    body = await request.json()
    next_run = body.get("next_run", (datetime.utcnow() + timedelta(minutes=5)).isoformat())
    Timers.create(
        name=body["name"],
        cron_expr=body.get("cron_expr", ""),
        action=body.get("action", "reminder"),
        payload=body.get("payload", {}),
        next_run=next_run,
    )
    return {"ok": True}


@app.post("/api/timers/{timer_id}/toggle")
async def toggle_timer(timer_id: int, request: Request):
    body = await request.json()
    Timers.toggle(timer_id, body.get("enabled", 1))
    return {"ok": True}


@app.delete("/api/timers/{timer_id}")
async def delete_timer(timer_id: int):
    Timers.delete(timer_id)
    return {"ok": True}


# ── Approvals ─────────────────────────────────────────────────────────
@app.get("/api/approvals")
async def get_approvals():
    return Approvals.all()


@app.post("/api/approvals")
async def create_approval(request: Request):
    body = await request.json()
    aid = Approvals.request(
        body["action_type"],
        body["description"],
        body.get("payload"),
    )
    return {"id": aid}


@app.post("/api/approvals/{approval_id}/decide")
async def decide_approval(approval_id: int, request: Request):
    body = await request.json()
    Approvals.decide(approval_id, body["status"], body.get("decided_by", "user"))
    return {"ok": True}


# ── Memory ────────────────────────────────────────────────────────────
@app.get("/api/memory")
async def get_memory():
    return Memory.all()


@app.post("/api/memory")
async def set_memory(request: Request):
    body = await request.json()
    Memory.set(body["key"], body["value"], body.get("category", "general"))
    return {"ok": True}


@app.delete("/api/memory/{key}")
async def delete_memory(key: str):
    Memory.delete(key)
    return {"ok": True}


# ── Dashboard ─────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def dashboard():
    return DASHBOARD_HTML


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Neural Agent — Always-On Harness</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:'SF Mono',Menlo,monospace;background:#0a0a0f;color:#c8d6e5;min-height:100vh}
.header{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #21262d;padding:1rem 2rem;display:flex;align-items:center;gap:1rem}
.header h1{font-size:1.3rem;background:linear-gradient(135deg,#58a6ff,#bc8cff);-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.header .status{margin-left:auto;display:flex;align-items:center;gap:.5rem;font-size:.8rem;color:#3fb950}
.header .status::before{content:'';width:8px;height:8px;border-radius:50%;background:#3fb950;animation:pulse 2s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}
.container{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:auto auto;gap:1rem;padding:1rem;max-width:1400px;margin:0 auto}
.panel{background:#0d1117;border:1px solid #21262d;border-radius:8px;overflow:hidden}
.panel-header{background:#161b22;padding:.6rem 1rem;font-size:.85rem;font-weight:600;color:#8b949e;display:flex;align-items:center;gap:.5rem;border-bottom:1px solid #21262d}
.panel-header .icon{font-size:1rem}
.panel-body{padding:.8rem;max-height:350px;overflow-y:auto}
.chat-panel{grid-column:1;grid-row:1/3}
.chat-panel .panel-body{max-height:500px;display:flex;flex-direction:column}
.messages{flex:1;overflow-y:auto;display:flex;flex-direction:column;gap:.5rem;padding-bottom:.5rem}
.msg{padding:.5rem .8rem;border-radius:8px;font-size:.85rem;max-width:85%;line-height:1.4;white-space:pre-wrap}
.msg.user{background:#1f6feb;color:#fff;align-self:flex-end;border-bottom-right-radius:2px}
.msg.assistant{background:#21262d;color:#c8d6e5;align-self:flex-start;border-bottom-left-radius:2px}
.chat-input{display:flex;gap:.5rem;margin-top:.5rem}
.chat-input input{flex:1;padding:.6rem .8rem;border:1px solid #30363d;border-radius:6px;background:#0d1117;color:#c8d6e5;font-family:inherit;font-size:.85rem}
.chat-input button{padding:.6rem 1.2rem;border:none;border-radius:6px;background:#238636;color:#fff;font-weight:600;cursor:pointer;font-size:.85rem}
.chat-input button:hover{background:#2ea043}
.item{padding:.5rem .6rem;border-bottom:1px solid #21262d;font-size:.8rem;display:flex;align-items:center;gap:.5rem}
.item:last-child{border-bottom:none}
.item .badge{font-size:.7rem;padding:2px 6px;border-radius:3px;font-weight:600}
.badge.pending{background:#d29922;color:#000}
.badge.processed,.badge.delivered,.badge.approved{background:#238636;color:#fff}
.badge.denied{background:#da3633;color:#fff}
.badge.enabled{background:#1f6feb;color:#fff}
.badge.disabled{background:#484f58;color:#8b949e}
.item .time{margin-left:auto;color:#484f58;font-size:.7rem;white-space:nowrap}
.item .content{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.btn-sm{font-size:.7rem;padding:2px 8px;border:1px solid #30363d;border-radius:4px;background:#21262d;color:#c8d6e5;cursor:pointer}
.btn-sm:hover{background:#30363d}
.btn-approve{border-color:#238636;color:#3fb950}
.btn-deny{border-color:#da3633;color:#f85149}
.btn-danger{border-color:#da3633;color:#f85149}
.add-form{display:flex;gap:.4rem;padding:.6rem;border-top:1px solid #21262d}
.add-form input,.add-form select{padding:.4rem;border:1px solid #30363d;border-radius:4px;background:#0d1117;color:#c8d6e5;font-size:.75rem;font-family:inherit}
.add-form input{flex:1}
.stats{display:grid;grid-template-columns:repeat(5,1fr);gap:.5rem;padding:.5rem 1rem;background:#0d1117;border-bottom:1px solid #21262d}
.stat{text-align:center;padding:.4rem}
.stat .num{font-size:1.4rem;font-weight:700;color:#58a6ff}
.stat .label{font-size:.65rem;color:#8b949e;text-transform:uppercase;letter-spacing:.5px}
.memory-item{display:flex;align-items:center;gap:.5rem}
.memory-item .key{color:#58a6ff;font-weight:600;min-width:100px}
.memory-item .val{flex:1;color:#c8d6e5}
.memory-item .cat{color:#8b949e;font-size:.7rem}
.arch-diagram{padding:1rem;font-size:.75rem;color:#8b949e;text-align:center;line-height:1.8}
.arch-diagram .flow{display:flex;align-items:center;justify-content:center;gap:.5rem;margin:.5rem 0;flex-wrap:wrap}
.arch-diagram .box{background:#21262d;border:1px solid #30363d;padding:.4rem .8rem;border-radius:4px;color:#58a6ff;font-weight:600}
.arch-diagram .arrow{color:#484f58;font-size:1.2rem}
</style>
</head>
<body>
<div class="header">
    <h1>🤖 Neural Agent Harness</h1>
    <div style="font-size:.8rem;color:#8b949e">Always-On Personal Agent • CMPE-297 Midterm</div>
    <div class="status">System Online</div>
</div>

<div class="stats" id="stats">
    <div class="stat"><div class="num" id="s-inbox">0</div><div class="label">Inbox</div></div>
    <div class="stat"><div class="num" id="s-outbox">0</div><div class="label">Outbox</div></div>
    <div class="stat"><div class="num" id="s-timers">0</div><div class="label">Timers</div></div>
    <div class="stat"><div class="num" id="s-approvals">0</div><div class="label">Approvals</div></div>
    <div class="stat"><div class="num" id="s-memory">0</div><div class="label">Memory</div></div>
</div>

<div class="container">
    <!-- Chat Panel -->
    <div class="panel chat-panel">
        <div class="panel-header"><span class="icon">💬</span> Agent Chat</div>
        <div class="panel-body">
            <div class="messages" id="messages"></div>
            <div class="chat-input">
                <input type="text" id="chat-input" placeholder="Talk to your agent... (try /help)">
                <button onclick="sendMessage()">Send</button>
            </div>
        </div>
    </div>

    <!-- Inbox Panel -->
    <div class="panel">
        <div class="panel-header"><span class="icon">📥</span> Inbox</div>
        <div class="panel-body" id="inbox-list"></div>
    </div>

    <!-- Outbox Panel -->
    <div class="panel">
        <div class="panel-header"><span class="icon">📤</span> Outbox</div>
        <div class="panel-body" id="outbox-list"></div>
    </div>

    <!-- Timers Panel -->
    <div class="panel">
        <div class="panel-header"><span class="icon">⏰</span> Timers / Schedulers</div>
        <div class="panel-body" id="timers-list"></div>
        <div class="add-form">
            <input type="text" id="timer-name" placeholder="Timer name">
            <select id="timer-action">
                <option value="reminder">Reminder</option>
                <option value="health_check">Health Check</option>
                <option value="dream">Dream Cycle</option>
            </select>
            <button class="btn-sm" onclick="addTimer()">Add</button>
        </div>
    </div>

    <!-- Approvals Panel -->
    <div class="panel">
        <div class="panel-header"><span class="icon">🔐</span> Permissions / Approvals</div>
        <div class="panel-body" id="approvals-list"></div>
        <div class="add-form">
            <input type="text" id="approval-desc" placeholder="Action description">
            <select id="approval-type">
                <option value="git_push">Git Push</option>
                <option value="deploy">Deploy</option>
                <option value="api_call">API Call</option>
                <option value="file_write">File Write</option>
                <option value="email_send">Send Email</option>
            </select>
            <button class="btn-sm" onclick="addApproval()">Request</button>
        </div>
    </div>

    <!-- Memory Panel -->
    <div class="panel">
        <div class="panel-header"><span class="icon">🧠</span> Memory</div>
        <div class="panel-body" id="memory-list"></div>
        <div class="add-form">
            <input type="text" id="mem-key" placeholder="Key">
            <input type="text" id="mem-val" placeholder="Value">
            <button class="btn-sm" onclick="addMemory()">Save</button>
        </div>
    </div>

    <!-- Architecture Diagram -->
    <div class="panel">
        <div class="panel-header"><span class="icon">🏗️</span> Harness Architecture</div>
        <div class="panel-body">
            <div class="arch-diagram">
                <div style="color:#58a6ff;font-weight:600;margin-bottom:.5rem">Message Flow</div>
                <div class="flow">
                    <div class="box">User</div>
                    <div class="arrow">→</div>
                    <div class="box">Channel</div>
                    <div class="arrow">→</div>
                    <div class="box">📥 Inbox</div>
                    <div class="arrow">→</div>
                    <div class="box">Worker</div>
                </div>
                <div class="flow">
                    <div class="box">Worker</div>
                    <div class="arrow">→</div>
                    <div class="box">🧠 Agent Brain</div>
                    <div class="arrow">→</div>
                    <div class="box">📤 Outbox</div>
                    <div class="arrow">→</div>
                    <div class="box">User</div>
                </div>
                <div style="margin-top:1rem;color:#58a6ff;font-weight:600">Supporting Systems</div>
                <div class="flow">
                    <div class="box">⏰ Timers</div>
                    <div class="box">🔐 Approvals</div>
                    <div class="box">🧠 Memory</div>
                    <div class="box">💾 SQLite</div>
                </div>
                <div style="margin-top:.8rem;font-size:.7rem">
                    Worker polls inbox every 1s • Timers inject messages • Approvals gate actions • Memory persists state
                </div>
            </div>
        </div>
    </div>
</div>

<script>
const API='/api';
let lastMsgCount=0;

async function sendMessage(){
    const inp=document.getElementById('chat-input');
    const msg=inp.value.trim();
    if(!msg)return;
    addChatBubble('user',msg);
    inp.value='';
    const res=await fetch(API+'/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:msg})});
    const data=await res.json();
    addChatBubble('assistant',data.response);
    refreshAll();
}

function addChatBubble(role,content){
    const el=document.getElementById('messages');
    const div=document.createElement('div');
    div.className='msg '+role;
    div.textContent=content;
    el.appendChild(div);
    el.scrollTop=el.scrollHeight;
}

document.getElementById('chat-input').addEventListener('keydown',e=>{if(e.key==='Enter')sendMessage()});

async function refreshAll(){
    const [inbox,outbox,timers,approvals,memory]=await Promise.all([
        fetch(API+'/inbox').then(r=>r.json()),
        fetch(API+'/outbox').then(r=>r.json()),
        fetch(API+'/timers').then(r=>r.json()),
        fetch(API+'/approvals').then(r=>r.json()),
        fetch(API+'/memory').then(r=>r.json()),
    ]);

    document.getElementById('s-inbox').textContent=inbox.length;
    document.getElementById('s-outbox').textContent=outbox.length;
    document.getElementById('s-timers').textContent=timers.length;
    document.getElementById('s-approvals').textContent=approvals.length;
    document.getElementById('s-memory').textContent=memory.length;

    renderInbox(inbox);
    renderOutbox(outbox);
    renderTimers(timers);
    renderApprovals(approvals);
    renderMemory(memory);
}

function renderInbox(items){
    document.getElementById('inbox-list').innerHTML=items.slice(0,20).map(i=>`
        <div class="item">
            <span class="badge ${i.status}">${i.status}</span>
            <span class="content">${esc(i.content)}</span>
            <span class="time">${i.channel} • ${shortTime(i.created_at)}</span>
        </div>`).join('')||'<div class="item" style="color:#484f58">No messages yet</div>';
}

function renderOutbox(items){
    document.getElementById('outbox-list').innerHTML=items.slice(0,20).map(i=>`
        <div class="item">
            <span class="badge ${i.status}">${i.status}</span>
            <span class="content">${esc(i.content)}</span>
            <span class="time">${i.channel} • ${shortTime(i.created_at)}</span>
        </div>`).join('')||'<div class="item" style="color:#484f58">No messages yet</div>';
}

function renderTimers(items){
    document.getElementById('timers-list').innerHTML=items.map(t=>`
        <div class="item">
            <span class="badge ${t.enabled?'enabled':'disabled'}">${t.enabled?'ON':'OFF'}</span>
            <span style="color:#58a6ff;font-weight:600">${esc(t.name)}</span>
            <span class="content" style="color:#8b949e">${t.action} ${t.cron_expr?'('+t.cron_expr+')':''}</span>
            <button class="btn-sm" onclick="toggleTimer(${t.id},${t.enabled?0:1})">${t.enabled?'Disable':'Enable'}</button>
            <button class="btn-sm btn-danger" onclick="deleteTimer(${t.id})">×</button>
        </div>`).join('')||'<div class="item" style="color:#484f58">No timers</div>';
}

function renderApprovals(items){
    document.getElementById('approvals-list').innerHTML=items.slice(0,20).map(a=>`
        <div class="item">
            <span class="badge ${a.status}">${a.status}</span>
            <span style="color:#bc8cff;font-weight:600">${esc(a.action_type)}</span>
            <span class="content">${esc(a.description)}</span>
            ${a.status==='pending'?`
                <button class="btn-sm btn-approve" onclick="decideApproval(${a.id},'approved')">✓</button>
                <button class="btn-sm btn-deny" onclick="decideApproval(${a.id},'denied')">✗</button>
            `:''}
            <span class="time">${shortTime(a.created_at)}</span>
        </div>`).join('')||'<div class="item" style="color:#484f58">No approval requests</div>';
}

function renderMemory(items){
    document.getElementById('memory-list').innerHTML=items.map(m=>`
        <div class="item memory-item">
            <span class="key">${esc(m.key)}</span>
            <span class="val">${esc(m.value)}</span>
            <span class="cat">${m.category}</span>
            <button class="btn-sm btn-danger" onclick="deleteMemory('${esc(m.key)}')">×</button>
        </div>`).join('')||'<div class="item" style="color:#484f58">No memories stored</div>';
}

async function addTimer(){
    const name=document.getElementById('timer-name').value.trim();
    const action=document.getElementById('timer-action').value;
    if(!name)return;
    await fetch(API+'/timers',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,action})});
    document.getElementById('timer-name').value='';
    refreshAll();
}

async function toggleTimer(id,enabled){
    await fetch(API+'/timers/'+id+'/toggle',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({enabled})});
    refreshAll();
}

async function deleteTimer(id){
    await fetch(API+'/timers/'+id,{method:'DELETE'});
    refreshAll();
}

async function addApproval(){
    const desc=document.getElementById('approval-desc').value.trim();
    const type=document.getElementById('approval-type').value;
    if(!desc)return;
    await fetch(API+'/approvals',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action_type:type,description:desc})});
    document.getElementById('approval-desc').value='';
    refreshAll();
}

async function decideApproval(id,status){
    await fetch(API+'/approvals/'+id+'/decide',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({status})});
    refreshAll();
}

async function addMemory(){
    const key=document.getElementById('mem-key').value.trim();
    const val=document.getElementById('mem-val').value.trim();
    if(!key||!val)return;
    await fetch(API+'/memory',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key,value:val})});
    document.getElementById('mem-key').value='';
    document.getElementById('mem-val').value='';
    refreshAll();
}

async function deleteMemory(key){
    await fetch(API+'/memory/'+key,{method:'DELETE'});
    refreshAll();
}

function esc(s){return s?String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'):'';}
function shortTime(t){if(!t)return'';const d=new Date(t+'Z');return d.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});}

refreshAll();
setInterval(refreshAll,3000);
</script>
</body>
</html>"""


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8080)
