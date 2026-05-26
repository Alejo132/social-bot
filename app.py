import os
import io
import sqlite3
import json
import urllib.parse
import requests as req_lib
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, g, send_file, Response
from dotenv import load_dotenv
from generador import generar_posts

load_dotenv()

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(__file__), "social.db")

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db


@app.teardown_appcontext
def close_db(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DB_PATH) as con:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS posts (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                negocio       TEXT NOT NULL,
                plataforma    TEXT NOT NULL,
                contenido     TEXT NOT NULL,
                hashtags      TEXT,
                imagen_sugerida TEXT,
                programado_para TEXT,
                publicado     INTEGER DEFAULT 0,
                created_at    TEXT DEFAULT (datetime('now'))
            )
            """
        )
        con.commit()


# ---------------------------------------------------------------------------
# HTML dashboard (inline)
# ---------------------------------------------------------------------------

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Social Bot — Dashboard</title>
<style>
  *{box-sizing:border-box;margin:0;padding:0}
  body{background:#080808;color:#fff;font-family:'Segoe UI',system-ui,sans-serif;min-height:100vh}
  a{color:#4ade80;text-decoration:none}
  h1{font-size:1.6rem;font-weight:700;letter-spacing:-0.5px}
  h2{font-size:1.1rem;font-weight:600;color:#a3e635;margin-bottom:.75rem}

  .topbar{display:flex;align-items:center;justify-content:space-between;padding:1rem 2rem;border-bottom:1px solid #1f1f1f;background:#0d0d0d}
  .topbar .logo{display:flex;align-items:center;gap:.5rem}
  .topbar .logo span{font-size:1.4rem}
  .nav a{margin-left:1.5rem;font-size:.9rem;color:#9ca3af;transition:color .2s}
  .nav a:hover{color:#4ade80}

  .stats{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem;padding:1.5rem 2rem}
  .stat-card{background:#111;border:1px solid #1f1f1f;border-radius:10px;padding:1.25rem;text-align:center}
  .stat-card .number{font-size:2.2rem;font-weight:800;color:#4ade80}
  .stat-card .label{font-size:.8rem;color:#9ca3af;margin-top:.25rem;text-transform:uppercase;letter-spacing:.5px}

  .main{display:grid;grid-template-columns:380px 1fr;gap:1.5rem;padding:0 2rem 2rem}

  /* Generator form */
  .gen-panel{background:#111;border:1px solid #1f1f1f;border-radius:12px;padding:1.5rem;height:fit-content;position:sticky;top:1rem}
  .form-group{margin-bottom:1rem}
  label{display:block;font-size:.8rem;color:#9ca3af;margin-bottom:.35rem;font-weight:500}
  input,select,textarea{width:100%;background:#1a1a1a;border:1px solid #2a2a2a;color:#fff;padding:.6rem .75rem;border-radius:7px;font-size:.9rem;outline:none;transition:border-color .2s;font-family:inherit}
  input:focus,select:focus,textarea:focus{border-color:#4ade80}
  textarea{resize:vertical;min-height:70px}
  select option{background:#1a1a1a}
  .checkboxes{display:flex;gap:1rem}
  .checkboxes label{display:flex;align-items:center;gap:.4rem;color:#d1d5db;font-size:.9rem;cursor:pointer}
  .checkboxes input[type=checkbox]{width:auto;accent-color:#4ade80}

  .btn{display:inline-flex;align-items:center;gap:.4rem;padding:.65rem 1.1rem;border-radius:7px;border:none;cursor:pointer;font-size:.85rem;font-weight:600;transition:all .2s}
  .btn-primary{background:#4ade80;color:#080808;width:100%;justify-content:center;margin-top:.5rem}
  .btn-primary:hover{background:#86efac}
  .btn-primary:disabled{background:#2d5a3d;color:#6b7280;cursor:not-allowed}
  .btn-sm{padding:.4rem .8rem;font-size:.8rem}
  .btn-copy{background:#1e3a2e;color:#4ade80;border:1px solid #166534}
  .btn-copy:hover{background:#166534}
  .btn-done{background:#1e293b;color:#60a5fa;border:1px solid #1d4ed8}
  .btn-done:hover{background:#1d4ed8;color:#fff}
  .btn-done.published{background:#14532d;color:#4ade80;border-color:#166534;cursor:default}

  /* Queue */
  .queue-panel{min-width:0}
  .filters{display:flex;gap:.75rem;margin-bottom:1rem;flex-wrap:wrap}
  .filter-btn{background:#1a1a1a;border:1px solid #2a2a2a;color:#9ca3af;padding:.4rem .9rem;border-radius:20px;font-size:.8rem;cursor:pointer;transition:all .2s}
  .filter-btn.active,.filter-btn:hover{background:#4ade80;color:#080808;border-color:#4ade80}

  .post-card{background:#111;border:1px solid #1f1f1f;border-radius:12px;padding:1.25rem;margin-bottom:.9rem;transition:border-color .2s}
  .post-card:hover{border-color:#2a2a2a}
  .post-card.published{opacity:.55}
  .post-header{display:flex;align-items:center;justify-content:space-between;margin-bottom:.75rem}
  .platform-badge{display:inline-flex;align-items:center;gap:.3rem;font-size:.75rem;font-weight:600;padding:.25rem .65rem;border-radius:20px}
  .platform-badge.instagram{background:#4f1d6b;color:#e879f9}
  .platform-badge.linkedin{background:#1e3a5f;color:#60a5fa}
  .post-meta{font-size:.75rem;color:#6b7280}
  .post-business{font-weight:600;color:#d1d5db;font-size:.85rem}

  .post-content{font-size:.9rem;line-height:1.55;color:#e5e7eb;margin-bottom:.75rem;white-space:pre-wrap}
  .hashtags{font-size:.8rem;color:#4ade80;margin-bottom:.75rem;line-height:1.5}
  .imagen-hint{font-size:.78rem;color:#6b7280;background:#0d0d0d;border:1px solid #1f1f1f;border-radius:6px;padding:.5rem .75rem;margin-bottom:.75rem}
  .imagen-hint strong{color:#9ca3af}

  .schedule-info{display:flex;align-items:center;gap:.4rem;font-size:.78rem;color:#9ca3af;margin-bottom:.9rem}
  .schedule-info .dot{width:6px;height:6px;border-radius:50%;background:#4ade80;flex-shrink:0}

  .post-actions{display:flex;gap:.6rem;flex-wrap:wrap}
  .copied-msg{color:#4ade80;font-size:.78rem;display:none}

  .spinner{width:16px;height:16px;border:2px solid #2d5a3d;border-top-color:#4ade80;border-radius:50%;animation:spin .7s linear infinite;display:inline-block}
  @keyframes spin{to{transform:rotate(360deg)}}

  .toast{position:fixed;bottom:1.5rem;right:1.5rem;background:#1a2e1a;border:1px solid #4ade80;color:#4ade80;padding:.75rem 1.25rem;border-radius:8px;font-size:.85rem;opacity:0;transform:translateY(10px);transition:all .3s;pointer-events:none;z-index:999}
  .toast.show{opacity:1;transform:translateY(0)}

  .empty-state{text-align:center;padding:3rem 1rem;color:#4b5563}
  .empty-state .icon{font-size:3rem;margin-bottom:1rem}

  @media(max-width:700px){
    .main{grid-template-columns:1fr}
    .stats{grid-template-columns:repeat(3,1fr)}
    .topbar{padding:.75rem 1rem}
    .stats,.main{padding-left:1rem;padding-right:1rem}
  }
</style>
</head>
<body>

<div class="topbar">
  <div class="logo">
    <span>📲</span>
    <h1>Social Bot</h1>
  </div>
  <nav class="nav">
    <a href="/">Dashboard</a>
    <a href="/imagenes" style="color:#a78bfa">🎨 Generador de Imágenes</a>
    <a href="/admin">Stats</a>
  </nav>
</div>

<div class="stats" id="stats-bar">
  <div class="stat-card"><div class="number" id="st-total">—</div><div class="label">Total posts</div></div>
  <div class="stat-card"><div class="number" id="st-pending">—</div><div class="label">Pendientes</div></div>
  <div class="stat-card"><div class="number" id="st-published">—</div><div class="label">Publicados</div></div>
</div>

<div class="main">

  <!-- Generator panel -->
  <div class="gen-panel">
    <h2>✨ Generar Posts</h2>
    <form id="gen-form">
      <div class="form-group">
        <label>Nombre del negocio</label>
        <input type="text" id="f-negocio" placeholder="Ej: Café Meridiano" required>
      </div>
      <div class="form-group">
        <label>Industria</label>
        <input type="text" id="f-industria" placeholder="Ej: restaurante, moda, tecnología">
      </div>
      <div class="form-group">
        <label>Producto principal</label>
        <input type="text" id="f-producto" placeholder="Ej: café de especialidad, ropa sostenible">
      </div>
      <div class="form-group">
        <label>Tono</label>
        <select id="f-tono">
          <option value="casual">Casual (amigable)</option>
          <option value="formal">Formal (corporativo)</option>
          <option value="energetico">Energético (entusiasta)</option>
        </select>
      </div>
      <div class="form-group">
        <label>Tema / Campaña</label>
        <textarea id="f-tema" placeholder="Ej: promoción de verano, lanzamiento de producto, consejos de uso..."></textarea>
      </div>
      <div class="form-group">
        <label>Plataformas</label>
        <div class="checkboxes">
          <label><input type="checkbox" id="f-ig" checked> Instagram</label>
          <label><input type="checkbox" id="f-li" checked> LinkedIn</label>
        </div>
      </div>
      <div class="form-group">
        <label>Posts por plataforma</label>
        <select id="f-cantidad">
          <option value="2">2</option>
          <option value="3" selected>3</option>
          <option value="5">5</option>
        </select>
      </div>
      <button class="btn btn-primary" id="gen-btn" type="submit">
        <span id="btn-label">Generar Posts</span>
      </button>
    </form>
  </div>

  <!-- Queue panel -->
  <div class="queue-panel">
    <h2>📋 Cola de Posts</h2>
    <div class="filters">
      <button class="filter-btn active" onclick="setFilter('all',this)">Todos</button>
      <button class="filter-btn" onclick="setFilter('pending',this)">Pendientes</button>
      <button class="filter-btn" onclick="setFilter('published',this)">Publicados</button>
      <button class="filter-btn" onclick="setFilter('instagram',this)">Instagram</button>
      <button class="filter-btn" onclick="setFilter('linkedin',this)">LinkedIn</button>
    </div>
    <div id="queue-list">
      <div class="empty-state"><div class="icon">📭</div><p>No hay posts todavía.<br>Genera tu primer contenido ↑</p></div>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
let allPosts = [];
let currentFilter = 'all';

function showToast(msg, color='#4ade80'){
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.style.color = color;
  t.style.borderColor = color;
  t.classList.add('show');
  setTimeout(()=> t.classList.remove('show'), 2800);
}

function setFilter(f, el){
  currentFilter = f;
  document.querySelectorAll('.filter-btn').forEach(b=>b.classList.remove('active'));
  el.classList.add('active');
  renderQueue();
}

function platformIcon(p){ return p==='instagram'?'📸':'💼'; }

function renderQueue(){
  const container = document.getElementById('queue-list');
  let posts = allPosts;
  if(currentFilter==='pending') posts = posts.filter(p=>!p.publicado);
  else if(currentFilter==='published') posts = posts.filter(p=>p.publicado);
  else if(currentFilter==='instagram') posts = posts.filter(p=>p.plataforma==='instagram');
  else if(currentFilter==='linkedin') posts = posts.filter(p=>p.plataforma==='linkedin');

  if(!posts.length){
    container.innerHTML = '<div class="empty-state"><div class="icon">🔍</div><p>Sin resultados para este filtro.</p></div>';
    return;
  }

  container.innerHTML = posts.map(p=>{
    const pub = p.publicado;
    const fecha = p.programado_para ? new Date(p.programado_para).toLocaleString('es-ES',{weekday:'short',month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'}) : 'Sin programar';
    return `<div class="post-card${pub?' published':''}" id="card-${p.id}">
      <div class="post-header">
        <div style="display:flex;align-items:center;gap:.6rem">
          <span class="platform-badge ${p.plataforma}">${platformIcon(p.plataforma)} ${p.plataforma}</span>
          <span class="post-business">${p.negocio}</span>
        </div>
        <span class="post-meta">#${p.id} · ${new Date(p.created_at).toLocaleDateString('es-ES')}</span>
      </div>
      <div class="post-content">${escHtml(p.contenido)}</div>
      ${p.hashtags?`<div class="hashtags">${escHtml(p.hashtags)}</div>`:''}
      ${p.imagen_sugerida?`
        <div class="imagen-hint"><strong>📷 Concepto:</strong> ${escHtml(p.imagen_sugerida)}</div>
        <div id="img-${p.id}" style="margin-bottom:.5rem"></div>
        <button class="btn btn-sm" id="imgbtn-${p.id}" data-id="${p.id}"
          style="background:#2d1a4d;color:#a78bfa;border:1px solid #7c3aed;margin-bottom:.75rem"
          onclick="generateImage(this)">
          🎨 Generar imagen con IA
        </button>
      `:''}
      <div class="schedule-info"><div class="dot"></div>Publicar el ${fecha}</div>
      <div class="post-actions">
        <button class="btn btn-sm btn-copy" onclick="copyPost(${p.id},'${p.plataforma}')">📋 Copiar</button>
        <span class="copied-msg" id="copied-${p.id}">¡Copiado!</span>
        ${pub
          ? `<button class="btn btn-sm btn-done published" disabled>✅ Publicado</button>`
          : `<button class="btn btn-sm btn-done" onclick="markPublished(${p.id})">Marcar publicado</button>`}
      </div>
    </div>`;
  }).join('');
}

function escHtml(s){ return s?s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'):''; }

function getPostById(id){ return allPosts.find(p=>p.id===id); }

function copyPost(id, platform){
  const p = getPostById(id);
  if(!p) return;
  let text = p.contenido;
  if(p.hashtags && platform==='instagram') text += '\\n\\n' + p.hashtags;
  else if(p.hashtags && platform==='linkedin') text += '\\n' + p.hashtags;
  navigator.clipboard.writeText(text).then(()=>{
    const el = document.getElementById('copied-'+id);
    if(el){ el.style.display='inline'; setTimeout(()=>el.style.display='none', 2000); }
    showToast('Contenido copiado al portapapeles');
  }).catch(()=> showToast('Error al copiar', '#f87171'));
}

async function markPublished(id){
  const r = await fetch('/marcar-publicado/'+id, {method:'POST'});
  if(r.ok){
    const p = getPostById(id);
    if(p) p.publicado = 1;
    renderQueue();
    loadStats();
    showToast('Post marcado como publicado ✅');
  } else {
    showToast('Error al actualizar', '#f87171');
  }
}

async function loadQueue(){
  const r = await fetch('/cola');
  allPosts = await r.json();
  renderQueue();
}

async function loadStats(){
  const r = await fetch('/admin');
  const s = await r.json();
  document.getElementById('st-total').textContent = s.total;
  document.getElementById('st-pending').textContent = s.pendientes;
  document.getElementById('st-published').textContent = s.publicados;
}

document.getElementById('gen-form').addEventListener('submit', async(e)=>{
  e.preventDefault();
  const ig = document.getElementById('f-ig').checked;
  const li = document.getElementById('f-li').checked;
  if(!ig && !li){ showToast('Selecciona al menos una plataforma', '#f87171'); return; }

  const plataformas = [];
  if(ig) plataformas.push('instagram');
  if(li) plataformas.push('linkedin');

  const btn = document.getElementById('gen-btn');
  const lbl = document.getElementById('btn-label');
  btn.disabled = true;
  lbl.innerHTML = '<span class="spinner"></span> Generando...';

  try{
    const body = {
      negocio: document.getElementById('f-negocio').value,
      industria: document.getElementById('f-industria').value,
      tema: document.getElementById('f-tema').value,
      plataforma: plataformas,
      cantidad: parseInt(document.getElementById('f-cantidad').value),
      tono: document.getElementById('f-tono').value,
      producto_principal: document.getElementById('f-producto').value,
    };
    const r = await fetch('/generar',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const data = await r.json();
    if(r.ok){
      showToast(`✨ ${data.generados} posts generados`);
      await loadQueue();
      await loadStats();
    } else {
      showToast(data.error||'Error al generar', '#f87171');
    }
  } catch(err){
    showToast('Error de red: '+err.message, '#f87171');
  } finally {
    btn.disabled = false;
    lbl.textContent = 'Generar Posts';
  }
});

function generateImage(btn) {
  const postId = parseInt(btn.dataset.id);
  const p = getPostById(postId);
  if (!p) return;

  btn.textContent = '⏳ Generando (30-60s)...';
  btn.disabled = true;

  const style = p.plataforma === 'instagram'
    ? 'professional sports photography, vibrant colors, high contrast, social media optimized, 4K ultra HD'
    : 'professional photography, clean dramatic lighting, LinkedIn cover style, corporate sports branding';
  const prompt = p.imagen_sugerida + ', ' + style + ', photorealistic, 8K';
  const url = '/generar-imagen?prompt=' + encodeURIComponent(prompt) + '&width=1080&height=1080&seed=' + postId;

  const container = document.getElementById('img-' + postId);
  container.innerHTML = '<div style="padding:1rem;text-align:center;color:#a78bfa;font-size:.8rem">⏳ Generando imagen con IA... puede tardar hasta 60 segundos</div>';

  const img = new Image();
  img.onload = function() {
    img.style.cssText = 'width:100%;border-radius:8px;margin-bottom:.5rem;display:block';
    container.innerHTML = '';
    container.appendChild(img);
    btn.textContent = '✅ Generada';
    const dl = document.createElement('a');
    dl.href = url; dl.target = '_blank';
    dl.className = 'btn btn-sm';
    dl.style.cssText = 'background:#1a2e1a;color:#4ade80;border:1px solid #166534;text-decoration:none;display:inline-flex;align-items:center;gap:.3rem;margin-left:.5rem;margin-bottom:.75rem';
    dl.textContent = '⬇️ Abrir imagen';
    btn.insertAdjacentElement('afterend', dl);
  };
  img.onerror = function() {
    container.innerHTML = '<div style="color:#f87171;font-size:.8rem;padding:.5rem">Error al generar. Pollinations puede estar lento — intentá de nuevo.</div>';
    btn.textContent = '🔄 Reintentar';
    btn.disabled = false;
  };
  img.src = url;
}

// Init
loadQueue();
loadStats();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def dashboard():
    return DASHBOARD_HTML


@app.route("/generar", methods=["POST"])
def generar():
    data = request.get_json(force=True)
    negocio = data.get("negocio", "").strip()
    industria = data.get("industria", "general").strip()
    tema = data.get("tema", "").strip()
    plataformas = data.get("plataforma", ["instagram", "linkedin"])
    cantidad = int(data.get("cantidad", 3))
    tono = data.get("tono", "casual")
    producto = data.get("producto_principal", "").strip()

    if not negocio or not tema:
        return jsonify({"error": "Se requieren 'negocio' y 'tema'"}), 400

    if isinstance(plataformas, str):
        plataformas = [plataformas]

    negocio_info = {
        "nombre": negocio,
        "industria": industria,
        "tono": tono,
        "producto_principal": producto,
    }

    db = get_db()
    total_generados = 0

    # Schedule posts starting from tomorrow, spread across days
    base_date = datetime.now() + timedelta(days=1)

    for plataforma in plataformas:
        try:
            posts = generar_posts(negocio_info, tema, plataforma, cantidad)
        except Exception as e:
            return jsonify({"error": f"Error al generar posts para {plataforma}: {str(e)}"}), 500

        for i, post in enumerate(posts):
            scheduled = base_date + timedelta(days=i)
            hora = post.get("mejor_hora", "09:00")
            programado_para = scheduled.strftime(f"%Y-%m-%d {hora}:00")

            db.execute(
                """INSERT INTO posts (negocio, plataforma, contenido, hashtags, imagen_sugerida, programado_para)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    negocio,
                    plataforma,
                    post.get("contenido", ""),
                    post.get("hashtags", ""),
                    post.get("imagen_sugerida", ""),
                    programado_para,
                ),
            )
            total_generados += 1

    db.commit()
    return jsonify({"generados": total_generados, "plataformas": plataformas})


@app.route("/cola")
def cola():
    db = get_db()
    rows = db.execute(
        "SELECT * FROM posts ORDER BY publicado ASC, programado_para ASC"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/marcar-publicado/<int:post_id>", methods=["POST"])
def marcar_publicado(post_id):
    db = get_db()
    result = db.execute("UPDATE posts SET publicado=1 WHERE id=?", (post_id,))
    db.commit()
    if result.rowcount == 0:
        return jsonify({"error": "Post no encontrado"}), 404
    return jsonify({"ok": True, "id": post_id})


@app.route("/admin")
def admin():
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
    publicados = db.execute("SELECT COUNT(*) FROM posts WHERE publicado=1").fetchone()[0]
    pendientes = total - publicados

    by_platform = db.execute(
        "SELECT plataforma, COUNT(*) as c FROM posts GROUP BY plataforma"
    ).fetchall()

    by_business = db.execute(
        "SELECT negocio, COUNT(*) as c FROM posts GROUP BY negocio ORDER BY c DESC LIMIT 10"
    ).fetchall()

    return jsonify(
        {
            "total": total,
            "publicados": publicados,
            "pendientes": pendientes,
            "por_plataforma": {r["plataforma"]: r["c"] for r in by_platform},
            "por_negocio": {r["negocio"]: r["c"] for r in by_business},
        }
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

IMAGENES_HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Generador de Imágenes IA · Social Bot</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#080808;color:#fff;font-family:'Segoe UI',system-ui,sans-serif;min-height:100vh}
.topbar{display:flex;align-items:center;justify-content:space-between;padding:1rem 2rem;border-bottom:1px solid #1f1f1f;background:#0d0d0d}
.logo{display:flex;align-items:center;gap:.5rem;font-size:1.4rem;font-weight:700}
nav a{margin-left:1.5rem;font-size:.9rem;color:#9ca3af;text-decoration:none}
nav a:hover{color:#a78bfa}
.page{display:grid;grid-template-columns:420px 1fr;gap:1.5rem;padding:2rem;max-width:1400px;margin:0 auto}
.panel{background:#0d0d0d;border:1px solid #1f1f1f;border-radius:16px;padding:1.75rem}
h2{font-size:1.1rem;font-weight:700;margin-bottom:1.25rem;color:#a78bfa}
.section-title{font-size:.7rem;font-weight:700;letter-spacing:2px;text-transform:uppercase;color:#6b7280;margin:1.2rem 0 .6rem}
label{display:block;font-size:.82rem;color:#9ca3af;margin-bottom:.35rem}
input[type=text],textarea,select{width:100%;background:#1a1a1a;border:1px solid #2a2a2a;color:#fff;padding:.6rem .8rem;border-radius:8px;font-size:.88rem;outline:none;font-family:inherit;transition:border-color .2s}
input[type=text]:focus,textarea:focus,select:focus{border-color:#7c3aed}
textarea{resize:vertical;min-height:80px}
.players-grid{display:grid;grid-template-columns:1fr 1fr;gap:.4rem;margin-bottom:.5rem}
.player-check{display:flex;align-items:center;gap:.5rem;background:#111;border:1px solid #222;border-radius:8px;padding:.45rem .7rem;cursor:pointer;transition:border-color .2s}
.player-check:hover{border-color:#7c3aed}
.player-check input{accent-color:#a78bfa;width:14px;height:14px}
.player-check label{font-size:.82rem;color:#d1d5db;cursor:pointer;margin:0}
.player-check .club{font-size:.68rem;color:#6b7280}
.style-grid{display:grid;grid-template-columns:1fr 1fr;gap:.4rem}
.style-card{background:#111;border:2px solid #222;border-radius:10px;padding:.7rem 1rem;cursor:pointer;transition:all .2s;text-align:center}
.style-card:hover,.style-card.selected{border-color:#7c3aed;background:#1a1030}
.style-card input{display:none}
.style-card .s-emoji{font-size:1.4rem;display:block;margin-bottom:.3rem}
.style-card .s-name{font-size:.8rem;font-weight:600;color:#d1d5db}
.format-row{display:flex;gap:.5rem}
.fmt-btn{flex:1;background:#111;border:2px solid #222;border-radius:8px;padding:.6rem;text-align:center;cursor:pointer;transition:all .2s;font-size:.8rem;color:#9ca3af}
.fmt-btn:hover,.fmt-btn.selected{border-color:#7c3aed;color:#a78bfa;background:#1a1030}
.btn-gen{width:100%;background:linear-gradient(135deg,#7c3aed,#a855f7);color:#fff;border:none;border-radius:10px;padding:.85rem;font-size:.95rem;font-weight:700;cursor:pointer;margin-top:1.25rem;transition:opacity .2s}
.btn-gen:hover{opacity:.9}
.btn-gen:disabled{opacity:.5;cursor:not-allowed}
.preview-area{min-height:400px;border-radius:12px;overflow:hidden;background:#111;border:1px solid #222;display:flex;align-items:center;justify-content:center;margin-bottom:1rem;position:relative}
.preview-area img{width:100%;height:100%;object-fit:contain;display:block}
.preview-placeholder{text-align:center;color:#4b5563;padding:2rem}
.preview-placeholder .icon{font-size:4rem;margin-bottom:1rem;display:block}
.loading-overlay{position:absolute;inset:0;background:rgba(0,0,0,.85);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1rem}
.spinner{width:48px;height:48px;border:3px solid #2d1a4d;border-top-color:#a78bfa;border-radius:50%;animation:spin .8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.loading-text{font-size:.9rem;color:#a78bfa}
.prompt-box{background:#111;border:1px solid #2a2a2a;border-radius:8px;padding:.75rem;font-size:.78rem;color:#9ca3af;line-height:1.6;margin-bottom:1rem;word-break:break-word}
.prompt-label{font-size:.65rem;color:#4b5563;text-transform:uppercase;letter-spacing:1.5px;margin-bottom:.3rem}
.action-row{display:flex;gap:.75rem;flex-wrap:wrap}
.btn-action{display:inline-flex;align-items:center;gap:.4rem;padding:.6rem 1.1rem;border-radius:8px;border:none;cursor:pointer;font-size:.85rem;font-weight:600;text-decoration:none;transition:all .2s}
.btn-dl{background:#1a2e1a;color:#4ade80;border:1px solid #166534}
.btn-dl:hover{background:#166534}
.btn-regen{background:#2d1a4d;color:#a78bfa;border:1px solid #7c3aed}
.btn-regen:hover{background:#3d2060}
.progress-bar{width:100%;height:4px;background:#1a1a1a;border-radius:2px;overflow:hidden;margin-top:.5rem}
.progress-fill{height:100%;background:linear-gradient(90deg,#7c3aed,#a855f7);animation:progress 45s linear forwards}
@keyframes progress{from{width:0%}to{width:95%}}
@media(max-width:900px){.page{grid-template-columns:1fr}.players-grid{grid-template-columns:1fr 1fr}}
</style>
</head>
<body>

<div class="topbar">
  <div class="logo">🎨 Generador de Imágenes IA</div>
  <nav>
    <a href="/">← Dashboard</a>
  </nav>
</div>

<div class="page">

  <!-- LEFT: Controls -->
  <div class="panel">
    <h2>⚙️ Configuración de imagen</h2>

    <div class="section-title">Descripción del concepto</div>
    <textarea id="concepto" rows="3" placeholder="Ej: Jugador festejando un gol en la final de Champions, estadio lleno, noche, confeti dorado..."></textarea>

    <div class="section-title">Jugadores a incluir</div>
    <div class="players-grid" id="players-grid">
      <div class="player-check"><input type="checkbox" id="p-mbappe" value="Kylian Mbappé"><label for="p-mbappe">Mbappé <span class="club">Real Madrid</span></label></div>
      <div class="player-check"><input type="checkbox" id="p-vini" value="Vinicius Jr"><label for="p-vini">Vinicius Jr <span class="club">Real Madrid</span></label></div>
      <div class="player-check"><input type="checkbox" id="p-bellingham" value="Jude Bellingham"><label for="p-bellingham">Bellingham <span class="club">Real Madrid</span></label></div>
      <div class="player-check"><input type="checkbox" id="p-haaland" value="Erling Haaland"><label for="p-haaland">Haaland <span class="club">Man City</span></label></div>
      <div class="player-check"><input type="checkbox" id="p-salah" value="Mohamed Salah"><label for="p-salah">Salah <span class="club">Liverpool</span></label></div>
      <div class="player-check"><input type="checkbox" id="p-yamal" value="Lamine Yamal"><label for="p-yamal">Lamine Yamal <span class="club">Barcelona</span></label></div>
      <div class="player-check"><input type="checkbox" id="p-pedri" value="Pedri"><label for="p-pedri">Pedri <span class="club">Barcelona</span></label></div>
      <div class="player-check"><input type="checkbox" id="p-rodri" value="Rodri"><label for="p-rodri">Rodri <span class="club">Man City</span></label></div>
      <div class="player-check"><input type="checkbox" id="p-saka" value="Bukayo Saka"><label for="p-saka">Saka <span class="club">Arsenal</span></label></div>
      <div class="player-check"><input type="checkbox" id="p-musiala" value="Jamal Musiala"><label for="p-musiala">Musiala <span class="club">Bayern</span></label></div>
      <div class="player-check"><input type="checkbox" id="p-cr7" value="Cristiano Ronaldo"><label for="p-cr7">Ronaldo <span class="club">Al-Nassr</span></label></div>
      <div class="player-check"><input type="checkbox" id="p-messi" value="Lionel Messi"><label for="p-messi">Messi <span class="club">Inter Miami</span></label></div>
    </div>
    <input type="text" id="jugador-custom" placeholder="O escribí otro jugador..." style="margin-top:.3rem">

    <div class="section-title">Estilo visual</div>
    <div class="style-grid">
      <div class="style-card selected" onclick="selectStyle(this,'champions')">
        <input type="radio" name="estilo" value="champions" checked>
        <span class="s-emoji">⭐</span><div class="s-name">Champions League</div>
      </div>
      <div class="style-card" onclick="selectStyle(this,'laliga')">
        <input type="radio" name="estilo" value="laliga">
        <span class="s-emoji">🇪🇸</span><div class="s-name">La Liga</div>
      </div>
      <div class="style-card" onclick="selectStyle(this,'premier')">
        <input type="radio" name="estilo" value="premier">
        <span class="s-emoji">🏴󠁧󠁢󠁥󠁮󠁧󠁿</span><div class="s-name">Premier League</div>
      </div>
      <div class="style-card" onclick="selectStyle(this,'mundial')">
        <input type="radio" name="estilo" value="mundial">
        <span class="s-emoji">🌍</span><div class="s-name">Mundial FIFA</div>
      </div>
    </div>

    <div class="section-title">Ambiente</div>
    <select id="ambiente">
      <option value="celebration">Celebración de gol — confeti, euforia</option>
      <option value="action">Acción en cancha — regate, disparo, salto</option>
      <option value="portrait">Retrato profesional — pose, estadio de fondo</option>
      <option value="trophy">Trofeo — levantando la Champions, podio</option>
      <option value="locker">Vestuario — pre-partido, concentración</option>
      <option value="training">Entrenamiento — campo de entrenamiento, intensidad</option>
    </select>

    <div class="section-title">Formato</div>
    <div class="format-row">
      <div class="fmt-btn selected" onclick="selectFormat(this,'1080x1080')">Instagram<br><span style="font-size:.7rem;color:#666">1:1 · 1080px</span></div>
      <div class="fmt-btn" onclick="selectFormat(this,'1080x1920')">Story<br><span style="font-size:.7rem;color:#666">9:16 · 1080px</span></div>
      <div class="fmt-btn" onclick="selectFormat(this,'1920x1080')">Banner<br><span style="font-size:.7rem;color:#666">16:9 · 1920px</span></div>
    </div>

    <button class="btn-gen" id="gen-btn" onclick="generarImagen()">🎨 Generar imagen</button>
  </div>

  <!-- RIGHT: Preview -->
  <div class="panel">
    <h2>🖼️ Resultado</h2>
    <div class="preview-area" id="preview-area">
      <div class="preview-placeholder">
        <span class="icon">🎨</span>
        <p>Tu imagen aparecerá acá</p>
        <p style="font-size:.8rem;margin-top:.5rem">La generación tarda 30-60 segundos</p>
      </div>
    </div>
    <div class="prompt-label">Prompt enviado a la IA</div>
    <div class="prompt-box" id="prompt-display">Completá el formulario y hacé clic en Generar.</div>
    <div class="action-row" id="action-row" style="display:none">
      <a class="btn-action btn-dl" id="btn-dl" href="#" target="_blank">⬇️ Abrir / Descargar</a>
      <button class="btn-action btn-regen" onclick="generarImagen()">🔄 Regenerar</button>
    </div>
  </div>

</div>

<script>
let selectedFormat = '1080x1080';
let selectedEstilo = 'champions';
let currentUrl = '';

const ESTILOS = {
  champions: 'UEFA Champions League official match photography, dramatic stadium floodlights, blue and silver color palette, starball logo visible, anthem night atmosphere, premium broadcast quality, Sony α1 camera',
  laliga: 'La Liga Santander official match photography, Spanish football atmosphere, vibrant orange accents, packed stadium, premium sports photography, Canon R5',
  premier: 'Premier League official photography, English football atmosphere, green pitch, dramatic cloud sky, BBC Sport broadcast quality, passionate crowd',
  mundial: 'FIFA World Cup official photography, national team jerseys, world cup trophy nearby, global celebration atmosphere, 4K HDR broadcast quality',
};

const AMBIENTES = {
  celebration: 'celebrating a goal, arms raised in triumph, ecstatic expression, teammates rushing to celebrate, confetti falling, crowd erupting',
  action: 'in full action, mid-sprint dribbling, explosive movement, ball at feet, intense focus, dynamic angle low perspective',
  portrait: 'professional portrait pose, confident stance, stadium lights bokeh background, jersey clearly visible, magazine cover quality',
  trophy: 'lifting the Champions League trophy high, golden confetti, team celebrating behind, pure euphoria, dramatic backlit silhouette',
  locker: 'focused pre-match concentration in the dressing room, tactical board visible, team unity atmosphere, dramatic lighting',
  training: 'intense training session, practice kit, focus and determination, sunrise training atmosphere, technical skill on display',
};

function selectStyle(card, val) {
  document.querySelectorAll('.style-card').forEach(c => c.classList.remove('selected'));
  card.classList.add('selected');
  selectedEstilo = val;
}

function selectFormat(btn, val) {
  document.querySelectorAll('.fmt-btn').forEach(b => b.classList.remove('selected'));
  btn.classList.add('selected');
  selectedFormat = val;
}

function buildPrompt() {
  const concepto = document.getElementById('concepto').value.trim();
  const customPlayer = document.getElementById('jugador-custom').value.trim();
  const checkedPlayers = [...document.querySelectorAll('#players-grid input:checked')].map(i => i.value);
  if (customPlayer) checkedPlayers.push(customPlayer);

  const ambiente = document.getElementById('ambiente').value;
  const estilo = ESTILOS[selectedEstilo];
  const ambDesc = AMBIENTES[ambiente];

  let parts = [];
  if (checkedPlayers.length > 0) {
    parts.push(checkedPlayers.join(' and '));
  }
  if (concepto) parts.push(concepto);
  parts.push(ambDesc);
  parts.push(estilo);
  parts.push('photorealistic, hyper detailed, 8K resolution, professional sports magazine quality, sharp focus');

  return parts.join(', ');
}

function generarImagen() {
  const prompt = buildPrompt();
  if (!prompt || prompt.length < 20) {
    alert('Completá al menos la descripción o elegí un jugador.');
    return;
  }

  const [w, h] = selectedFormat.split('x');
  const seed = Math.floor(Math.random() * 99999);
  const url = `/generar-imagen?prompt=${encodeURIComponent(prompt)}&width=${w}&height=${h}&seed=${seed}`;

  currentUrl = url;
  document.getElementById('prompt-display').textContent = prompt;
  document.getElementById('action-row').style.display = 'none';
  document.getElementById('gen-btn').disabled = true;

  const preview = document.getElementById('preview-area');
  preview.innerHTML = `
    <div class="loading-overlay">
      <div class="spinner"></div>
      <div class="loading-text">Generando imagen con IA...</div>
      <div style="font-size:.75rem;color:#6b7280;text-align:center">Puede tardar hasta 60 segundos</div>
      <div class="progress-bar"><div class="progress-fill"></div></div>
    </div>`;

  const img = new Image();
  img.onload = function() {
    img.style.cssText = 'width:100%;height:100%;object-fit:contain;display:block';
    preview.innerHTML = '';
    preview.appendChild(img);
    document.getElementById('gen-btn').disabled = false;
    document.getElementById('btn-dl').href = url;
    document.getElementById('action-row').style.display = 'flex';
  };
  img.onerror = function() {
    preview.innerHTML = `<div style="text-align:center;color:#f87171;padding:2rem">
      <div style="font-size:2rem;margin-bottom:.5rem">❌</div>
      <p>Error al generar. Pollinations puede estar lento.</p>
      <p style="font-size:.8rem;margin-top:.5rem;color:#6b7280">Intentá de nuevo en unos segundos.</p>
    </div>`;
    document.getElementById('gen-btn').disabled = false;
  };
  img.src = url;
}
</script>
</body>
</html>
"""


@app.route("/imagenes")
def imagenes():
    return IMAGENES_HTML


@app.route("/generar-imagen")
def generar_imagen_proxy():
    prompt = request.args.get("prompt", "").strip()
    width = request.args.get("width", "1080")
    height = request.args.get("height", "1080")
    seed = request.args.get("seed", "42")
    if not prompt:
        return jsonify({"error": "prompt requerido"}), 400
    url = (
        f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}"
        f"?width={width}&height={height}&nologo=true&seed={seed}"
    )
    try:
        r = req_lib.get(url, timeout=90, stream=True)
        if r.status_code == 200:
            return send_file(io.BytesIO(r.content), mimetype=r.headers.get("Content-Type", "image/jpeg"))
        return Response("Error de API", status=502)
    except req_lib.exceptions.Timeout:
        return Response("Timeout", status=504)
    except Exception as e:
        return Response(str(e), status=500)


@app.route("/health")
def health():
    return {"status": "ok"}, 200


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5003, debug=True)
