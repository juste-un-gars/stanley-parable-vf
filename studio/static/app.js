/* Studio doublage — interface (V1)
   Écran 1 : liste des répliques (#/)
   Écran 2 : réplique (#/r/<nom>) : original, texte, bande rythmo + enregistrement, prises */
'use strict';

const PX_PAR_SECONDE = 200;      // vitesse FIXE de la bande rythmo (comme en studio)
const PRE_DECOMPTE = 2.0;        // secondes avant le début (3 bips à -1,5 / -1 / -0,5 s)
const MARGE_FIN = 0.6;           // l'enregistrement continue un peu après la durée anglaise
const DEBIT_NATUREL = 13.5;      // caractères / seconde de parole (débit moyen du narrateur) ; au-delà la bande colore le texte
const CARS_ESTIMATION = 13.0;    // caractères FR / seconde de réplique (calibré sur les 1 861 répliques, comme le serveur)
const POSITION_BARRE = 0.28;     // position de la barre fixe (fraction de la largeur)

const EMOTIONS_IA = { neutre: 'Neutre (ton de la voix de référence)', joyeux: 'Joyeux', fort: 'Fort / crié', colere: 'En colère', triste: 'Triste', doux: 'Doux / murmuré' };

const STATUTS = {
  a_faire: '⚪ à faire', probleme: '⚠️ à surveiller', enregistree: '🎙️ enregistrée', validee: '✅ validée',
};

const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const fmt = s => (s == null ? '—' : s.toFixed(2).replace('.', ',') + ' s');
const api = async (url, opts = {}) => {
  const r = await fetch(url, opts);
  if (!r.ok) throw new Error((await r.text()) || r.statusText);
  return r.json();
};
const nettoyer = s => (s || '').replace(/<split=[\d.]+>/g, ' ').replace(/<[^>]*>/g, '').replace(/\*[^*\n]+\*/g, '')
  .replace(/ /g, ' ').replace(/\s+/g, ' ').trim();
function toast(msg, ms = 2200) {
  const t = document.createElement('div'); t.className = 'toast'; t.textContent = msg;
  document.body.appendChild(t); setTimeout(() => t.remove(), ms);
}
function classeEcart(ecart) {
  const a = Math.abs(ecart);
  return a < 0.05 ? 'ok' : a < 0.15 ? 'moyen' : 'mauvais';
}
// pour une ESTIMATION : seul le « trop long » est un souci (plus court = on peut ralentir / marquer des pauses)
function classeEstimation(ecart) {
  return ecart <= 0.05 ? 'ok' : ecart < 0.15 ? 'moyen' : 'mauvais';
}

/* ------------------------------------------------------------------ routeur */
let nettoyagePage = null;
window.addEventListener('hashchange', route);
document.addEventListener('DOMContentLoaded', route);   // après lecture de tout le script (constantes des pages)

function route() {
  if (nettoyagePage) { nettoyagePage(); nettoyagePage = null; }
  const h = location.hash || '#/';
  const m = h.match(/^#\/r\/(.+)$/);
  if (m) pageReplique(decodeURIComponent(m[1]));
  else if (h === '#/voix') pageVoix();
  else pageListe();
}

/* ------------------------------------------------------------------ écran 1 : liste */
let cacheListe = null;

async function pageListe() {
  const app = $('#app');
  app.innerHTML = 'Chargement de la liste…';
  cacheListe = await api('/api/repliques');
  majProgression(cacheListe);
  const scenes = [...new Set(cacheListe.map(r => r.scene))];
  const f = JSON.parse(localStorage.getItem('filtres') || '{}');
  app.innerHTML = `
    <div class="filtres">
      <input type="search" id="f-texte" placeholder="Rechercher (FR, EN ou clé)…" value="${esc(f.texte || '')}">
      <select id="f-scene"><option value="">Toutes les scènes (${scenes.length})</option>
        ${scenes.map(s => `<option ${s === f.scene ? 'selected' : ''}>${esc(s)}</option>`).join('')}</select>
      <select id="f-statut"><option value="">Tous les statuts</option>
        ${Object.entries(STATUTS).map(([k, v]) => `<option value="${k}" ${k === f.statut ? 'selected' : ''}>${v}</option>`).join('')}</select>
      <label><input type="checkbox" id="f-diff" ${f.diff ? 'checked' : ''}> difficiles seulement</label>
      <span class="compteur" id="compteur"></span>
    </div>
    <table class="liste"><thead><tr>
      <th>Réplique</th><th>Texte français</th><th class="num">Durée EN</th><th class="num">Estim. FR</th><th>Statut</th>
    </tr></thead><tbody id="corps"></tbody></table>`;
  const majFiltre = () => {
    const filt = {
      texte: $('#f-texte').value.trim().toLowerCase(), scene: $('#f-scene').value,
      statut: $('#f-statut').value, diff: $('#f-diff').checked,
    };
    localStorage.setItem('filtres', JSON.stringify(filt));
    dessinerListe(filt);
  };
  ['#f-texte', '#f-scene', '#f-statut', '#f-diff'].forEach(s => $(s).addEventListener('input', majFiltre));
  majFiltre();
  const y = sessionStorage.getItem('scrollListe');
  if (y) window.scrollTo(0, +y);
  const memoScroll = () => sessionStorage.setItem('scrollListe', String(window.scrollY));
  window.addEventListener('scroll', memoScroll);
  nettoyagePage = () => window.removeEventListener('scroll', memoScroll);
}

function dessinerListe(f) {
  const lignes = cacheListe.filter(r =>
    (!f.scene || r.scene === f.scene) && (!f.statut || r.statut === f.statut) &&
    (!f.diff || r.motifs.length || r.trop_long) &&
    (!f.texte || (r.nom + ' ' + r.texte_fr + ' ' + r.texte_en).toLowerCase().includes(f.texte)));
  $('#compteur').textContent = `${lignes.length} réplique(s)`;
  let html = '', scene = null;
  for (const r of lignes) {
    if (r.scene !== scene) { scene = r.scene; html += `<tr class="scene"><td colspan="5">${esc(scene)}</td></tr>`; }
    const estClasse = r.duree_en ? classeEstimation((r.estimation_fr - r.duree_en) / r.duree_en) : '';
    const badges = r.motifs.map(m => `<span class="badge alerte">${esc(m)}</span>`).join('') +
      (r.trop_long ? '<span class="badge alerte">texte probablement trop long</span>' : '') +
      (r.modifie ? '<span class="badge modif">texte modifié</span>' : '');
    html += `<tr class="ligne" data-nom="${esc(r.nom)}">
      <td class="cle">${esc(r.nom.replace(/^voice_/, ''))}</td>
      <td class="texte-court">${esc(r.texte_fr) || '<i class="aide">(sans texte)</i>'}<br>${badges}</td>
      <td class="num">${fmt(r.duree_en)}</td><td class="num ${estClasse}">≈ ${fmt(r.estimation_fr)}</td>
      <td class="statut">${STATUTS[r.statut]}${r.nb_prises ? ` <span class="aide">(${r.nb_prises})</span>` : ''}</td></tr>`;
  }
  $('#corps').innerHTML = html || '<tr><td colspan="5" class="aide">Aucune réplique ne correspond.</td></tr>';
  $('#corps').onclick = e => {
    const tr = e.target.closest('tr.ligne');
    if (tr) location.hash = '#/r/' + encodeURIComponent(tr.dataset.nom);
  };
}

function majProgression(liste) {
  const n = liste.length, v = liste.filter(r => r.statut === 'validee').length, e = liste.filter(r => r.nb_prises).length;
  $('#progression-haut').innerHTML = `${v} / ${n} validées · ${e} avec au moins une prise
    <div class="jauge"><div style="width:${(100 * v / n).toFixed(2)}%"></div></div>`;
}

/* ------------------------------------------------------------------ moteur audio (partagé) */
const audio = {
  ctx: null, micNode: null, captureNode: null, stream: null, blocs: null,
  async init() {
    if (!this.ctx) this.ctx = new AudioContext({ latencyHint: 'interactive' });
    if (this.ctx.state === 'suspended') await this.ctx.resume();
    return this.ctx;
  },
  async micro() {
    await this.init();
    if (this.captureNode) return;
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 } });
    await this.ctx.audioWorklet.addModule('capture-worklet.js');
    this.micNode = this.ctx.createMediaStreamSource(this.stream);
    this.captureNode = new AudioWorkletNode(this.ctx, 'capture');
    const muet = this.ctx.createGain(); muet.gain.value = 0;
    this.micNode.connect(this.captureNode).connect(muet).connect(this.ctx.destination);
    this.captureNode.port.onmessage = e => { if (this.blocs) this.blocs.push(e.data); };
  },
  bip(t, freq = 1000, duree = 0.08) {
    const o = this.ctx.createOscillator(), g = this.ctx.createGain();
    o.frequency.value = freq; g.gain.setValueAtTime(0.25, t); g.gain.setValueAtTime(0, t + duree);
    o.connect(g).connect(this.ctx.destination); o.start(t); o.stop(t + duree + 0.02);
  },
  jouer(buffer, quand = 0, offset = 0) {
    const s = this.ctx.createBufferSource(); s.buffer = buffer; s.connect(this.ctx.destination);
    s.start(quand || this.ctx.currentTime, offset); return s;
  },
};

function encoderWav(echantillons, sr) {
  const buf = new ArrayBuffer(44 + echantillons.length * 2), v = new DataView(buf);
  const ecr = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  ecr(0, 'RIFF'); v.setUint32(4, 36 + echantillons.length * 2, true); ecr(8, 'WAVE'); ecr(12, 'fmt ');
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, sr, true);
  v.setUint32(28, sr * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); ecr(36, 'data');
  v.setUint32(40, echantillons.length * 2, true);
  for (let i = 0; i < echantillons.length; i++) {
    const x = Math.max(-1, Math.min(1, echantillons[i]));
    v.setInt16(44 + i * 2, x < 0 ? x * 0x8000 : x * 0x7fff, true);
  }
  return new Blob([buf], { type: 'audio/wav' });
}

function pics(buffer, pas = 0.01) {
  const d = buffer.getChannelData(0), n = Math.floor(pas * buffer.sampleRate), out = [];
  for (let i = 0; i < d.length; i += n) {
    let m = 0; for (let j = i; j < Math.min(i + n, d.length); j++) m = Math.max(m, Math.abs(d[j]));
    out.push(m);
  }
  return out;
}

/* ------------------------------------------------------------------ bande rythmo : mise en place du texte */
function construireBande(rep, frSegments) {
  // -> {mots:[{mot,t0,t1,densite}], pauses:[t], splits:[t]}
  const zones = (rep.fiche && rep.fiche.zones_parole) || [];
  const duree = rep.duree_en || 5;
  const mots = [], splits = [];
  frSegments.forEach((seg, k) => {
    const debut = seg.debut, fin = k + 1 < frSegments.length ? frSegments[k + 1].debut : duree;
    if (k > 0) splits.push(debut);
    const texte = nettoyer(seg.texte);
    if (!texte) return;
    let zs = zones.map(([a, b]) => [Math.max(a, debut), Math.min(b, fin)]).filter(([a, b]) => b - a > 0.05);
    if (!zs.length) zs = [[debut + 0.05, Math.max(debut + 0.3, fin - 0.05)]];
    const ws = texte.split(' ');
    const poids = ws.map(w => w.length + 1), totalP = poids.reduce((a, b) => a + b, 0);
    const durZ = zs.map(([a, b]) => b - a), totalD = durZ.reduce((a, b) => a + b, 0);
    // répartition des mots entre les zones de parole, au prorata des durées
    let iz = 0, cumD = durZ[0], cumP = 0;
    const parZone = zs.map(() => []);
    ws.forEach((w, i) => {
      const milieu = (cumP + poids[i] / 2) / totalP;
      while (iz < zs.length - 1 && milieu > cumD / totalD) { iz++; cumD += durZ[iz]; }
      parZone[iz].push(i); cumP += poids[i];
    });
    parZone.forEach((idx, z) => {
      if (!idx.length) return;
      const [a, b] = zs[z], p = idx.reduce((s, i) => s + poids[i], 0);
      let t = a;
      idx.forEach(i => {
        const d = (b - a) * poids[i] / p;
        mots.push({ mot: ws[i], t0: t, t1: t + d, densite: ws[i].length / Math.max(d, 0.05) });
        t += d;
      });
    });
  });
  mots.sort((x, y) => x.t0 - y.t0);
  const pauses = [];
  for (let i = 1; i < mots.length; i++) if (mots[i].t0 - mots[i - 1].t1 > 0.25) pauses.push((mots[i].t0 + mots[i - 1].t1) / 2);
  return { mots, pauses, splits, duree };
}

function dessinerBande(canvas, bande, t, onde) {
  const dpr = window.devicePixelRatio || 1, W = canvas.clientWidth, H = canvas.clientHeight;
  if (canvas.width !== W * dpr) { canvas.width = W * dpr; canvas.height = H * dpr; }
  const g = canvas.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.fillStyle = '#101216'; g.fillRect(0, 0, W, H);
  const barre = W * POSITION_BARRE, x = te => barre + (te - t) * PX_PAR_SECONDE;
  const hTexte = H * 0.62;
  // bande (fond)
  g.fillStyle = '#1a1d24'; g.fillRect(0, 10, W, hTexte - 10);
  // zone avant 0 et après la fin
  g.fillStyle = '#0c0d10'; g.fillRect(0, 10, Math.max(0, x(0)), hTexte - 10);
  g.fillRect(x(bande.duree), 10, W, hTexte - 10);
  // graduations (secondes)
  g.fillStyle = '#5a6070'; g.font = '11px Consolas, monospace'; g.textAlign = 'center';
  for (let s = Math.floor(t - barre / PX_PAR_SECONDE); s <= t + W / PX_PAR_SECONDE; s++) {
    if (s < 0 || s > bande.duree + 1) continue;
    g.fillRect(x(s), 0, 1, 7); g.fillText(s + ' s', x(s), H - 3);
  }
  // splits (changement de sous-titre)
  g.strokeStyle = '#f2c14e88'; g.setLineDash([4, 4]);
  bande.splits.forEach(s => { g.beginPath(); g.moveTo(x(s), 10); g.lineTo(x(s), H - 14); g.stroke(); });
  g.setLineDash([]);
  // pauses
  g.fillStyle = '#e5534b'; g.font = 'bold 26px Segoe UI'; g.textAlign = 'center';
  bande.pauses.forEach(p => g.fillText('‖', x(p), hTexte / 2 + 20));
  // mots (étirés / serrés selon le temps qu'ils occupent)
  g.textBaseline = 'middle'; g.textAlign = 'left';
  const police = 30; g.font = `${police}px Segoe UI`;
  for (const m of bande.mots) {
    const x0 = x(m.t0), x1 = x(m.t1);
    if (x1 < -50 || x0 > W + 50) continue;
    const largeur = Math.max(4, x1 - x0 - 6), naturel = g.measureText(m.mot).width;
    const passe = m.t1 < t, encours = m.t0 <= t && t <= m.t1;
    g.fillStyle = passe ? '#5d6472' : encours ? '#ffffff' :
      m.densite > DEBIT_NATUREL * 1.5 ? '#e5534b' : m.densite > DEBIT_NATUREL * 1.15 ? '#e0823d' : '#e6e8ee';
    const y = hTexte / 2 + 5;
    if (naturel * 1.4 < largeur && m.mot.length <= 3) {       // mot court étiré : on le centre (il dure, sans l'éclater)
      g.fillText(m.mot, x0 + (largeur - naturel) / 2, y);
    } else if (naturel * 1.4 < largeur) {                       // mot long très étiré : on espace les lettres
      const pas = largeur / m.mot.length;
      [...m.mot].forEach((c, i) => g.fillText(c, x0 + i * pas + (pas - g.measureText(c).width) / 2, y));
    } else {                                                    // sinon : compression / étirement horizontal
      g.save(); g.translate(x0, y); g.scale(Math.max(0.3, largeur / naturel), 1); g.fillText(m.mot, 0, 0); g.restore();
    }
  }
  // forme d'onde anglaise
  if (onde) {
    const y0 = hTexte + 4, h = H - y0 - 18, mid = y0 + h / 2;
    g.fillStyle = '#3d6fb0';
    for (let px = 0; px < W; px += 2) {
      const te = t + (px - barre) / PX_PAR_SECONDE, i = Math.floor(te * 100);
      if (i < 0 || i >= onde.length) continue;
      const a = onde[i] * h / 2; g.fillRect(px, mid - a, 2, Math.max(1, 2 * a));
    }
  }
  // barre fixe
  g.fillStyle = '#e5534b'; g.fillRect(barre - 1.5, 0, 3, H - 12);
  g.fillStyle = '#e6e8ee'; g.font = 'bold 13px Consolas, monospace'; g.textAlign = 'left';
  g.fillText(t < 0 ? `-${(-t).toFixed(1)}` : t.toFixed(2) + ' s', 8, 22);
}

function dessinerOndeStatique(canvas, onde, rep, curseur) {
  const dpr = window.devicePixelRatio || 1, W = canvas.clientWidth, H = canvas.clientHeight;
  if (canvas.width !== W * dpr) { canvas.width = W * dpr; canvas.height = H * dpr; }
  const g = canvas.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.fillStyle = '#101216'; g.fillRect(0, 0, W, H);
  const d = rep.duree_en || 1, x = t => t / d * W;
  g.fillStyle = '#1c2a3d';
  ((rep.fiche && rep.fiche.zones_parole) || []).forEach(([a, b]) => g.fillRect(x(a), 0, x(b) - x(a), H));
  g.fillStyle = '#539bf5';
  if (onde) for (let px = 0; px < W; px++) {
    const i = Math.floor(px / W * d * 100), a = (onde[i] || 0) * H / 2;
    g.fillRect(px, H / 2 - a, 1, Math.max(1, 2 * a));
  }
  g.strokeStyle = '#f2c14e'; g.setLineDash([3, 3]);
  rep.en_segments.slice(1).forEach(s => { g.beginPath(); g.moveTo(x(s.debut), 0); g.lineTo(x(s.debut), H); g.stroke(); });
  g.setLineDash([]);
  if (curseur != null) { g.fillStyle = '#e5534b'; g.fillRect(x(curseur) - 1, 0, 2, H); }
}

/* ------------------------------------------------------------------ écran 2 : réplique */
async function pageReplique(nom) {
  const app = $('#app');
  app.innerHTML = 'Chargement…';
  let rep = await api('/api/replique/' + encodeURIComponent(nom));
  if (!cacheListe) { cacheListe = await api('/api/repliques'); }
  majProgression(cacheListe);
  let bufferEN = null, onde = null, bande = null;
  let session = null;            // enregistrement ou répétition en cours
  let lecteurEN = null, rafStatique = null;
  const prefs = JSON.parse(localStorage.getItem('prefs') || '{"casque":false}');

  app.innerHTML = `
    <div class="entete">
      <a href="#/">← Liste</a>
      <h1>${esc(rep.nom.replace(/^voice_/, ''))}</h1>
      <span class="badge">${esc(rep.scene)}</span>
      ${rep.motifs.map(m => `<span class="badge alerte">${esc(m)}</span>`).join('')}
      <div class="nav">
        <button id="b-prec" ${rep.precedente ? '' : 'disabled'}>◀ Précédente</button>
        <button id="b-suiv" ${rep.suivante ? '' : 'disabled'}>Suivante ▶</button>
      </div>
    </div>

    <div class="bloc">
      <h2>Original anglais <span class="droite">Durée : <span class="duree-gros">${fmt(rep.duree_en)}</span>
        · fin de parole ${fmt(rep.fin_parole_en)}</span></h2>
      <canvas id="onde-en" style="height:70px"></canvas>
      <div class="ligne-ctrl"><button id="b-ecouter-en">▶ Écouter l'anglais</button>
        <span class="aide">Zones bleutées = parole · traits jaunes = changement de sous-titre</span></div>
    </div>

    <div class="bloc">
      <h2>Texte <span class="droite estimation" id="estimation"></span></h2>
      <div class="segments" id="segments"></div>
      <div class="ligne-ctrl">
        <button id="b-sauver-texte" disabled>💾 Enregistrer le texte</button>
        <button id="b-revenir" ${rep.modifie ? '' : 'disabled'}>↺ Revenir au texte officiel</button>
        <button id="b-raccourcir" title="L'IA de texte locale (qwen3) propose des versions plus courtes ; rien n'est enregistré sans toi">✂ Proposer plus court</button>
        <span class="aide" id="info-texte"></span>
      </div>
      <div id="propositions"></div>
    </div>

    <div class="bloc">
      <h2>Bande rythmo <span class="droite aide">Lis chaque mot quand il passe sous la barre rouge · ‖ = pause · orange/rouge = débit rapide</span></h2>
      <canvas id="bande" style="height:170px"></canvas>
      <div class="ligne-ctrl">
        <button class="principal" id="b-enreg">● Enregistrer</button>
        <button id="b-repeter">▶ Répéter sans enregistrer</button>
        <button id="b-stop" disabled>■ Stop</button>
        <label><input type="checkbox" id="c-casque" ${prefs.casque ? 'checked' : ''}> Anglais au casque pendant la prise</label>
        <span class="etat-enreg" id="etat-enreg"></span>
      </div>
      <div class="aide" style="margin-top:6px"><kbd>Espace</kbd> enregistrer / arrêter · <kbd>R</kbd> réécouter la dernière prise ·
        <kbd>Échap</kbd> annuler · <kbd>←</kbd> <kbd>→</kbd> réplique précédente / suivante</div>
    </div>

    <div class="bloc prises">
      <h2>Prises <span class="droite aide">« Valider » = version finale de la réplique (une seule à la fois) · La fin de chaque prise est coupée automatiquement 0,3 s après ta dernière parole (l'original est gardé) ·
        Écart = fin de ta parole comparée à celle de l'anglais (vert &lt; 5 %, orange &lt; 15 %, rouge au-delà)</span></h2>
      <div id="liste-prises"></div>
    </div>

    <div class="bloc prises">
      <h2>Version IA <span class="droite aide">Synthèse CosyVoice3 avec la voix du narrateur, sur le texte actuel · vitesse ajustée pour viser la durée anglaise</span></h2>
      <div class="ligne-ctrl" style="margin:0 0 10px">
        <select id="s-emotion">${Object.entries(EMOTIONS_IA).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select>
        <button id="b-ia">🤖 Générer</button><span class="aide" id="etat-ia"></span>
      </div>
      <div id="liste-ia"></div>
    </div>

    <div class="bloc">
      <h2>Notes</h2>
      <textarea id="notes" placeholder="Remarques sur cette réplique…">${esc(rep.notes)}</textarea>
    </div>`;

  /* ---- texte */
  function afficherSegments() {
    const en = rep.en_segments, off = rep.fr_officiel_segments, fr = rep.fr_segments;
    let html = '<div class="aide">Début</div><div class="aide">Anglais</div><div class="aide">Français (à dire = sous-titre)</div>';
    fr.forEach((s, k) => {
      const modifie = s.texte !== off[k].texte;
      html += `<div class="t">${s.debut.toFixed(2)} s</div>
        <div class="en">${esc(nettoyer(en[k] ? en[k].texte : '')) || '<i>(rien)</i>'}</div>
        <div><textarea data-k="${k}" rows="2">${esc(s.texte)}</textarea>
          ${modifie ? `<div class="off">Officiel : ${esc(off[k].texte) || '(vide)'}</div>` : ''}</div>`;
    });
    $('#segments').innerHTML = html;
    $('#segments').querySelectorAll('textarea').forEach(ta => ta.addEventListener('input', texteChange));
    majEstimation(rep.estimation_fr);
    $('#info-texte').textContent = rep.modifie ? `Texte modifié le ${rep.modifie_le} (le sous-titre suivra)` : 'Texte officiel du jeu';
    bande = construireBande(rep, rep.fr_segments);
    dessinerRepos();
  }
  function segmentsSaisis() { return [...$('#segments').querySelectorAll('textarea')].map(t => t.value); }
  function estimer(segs) {
    const t = nettoyer(segs.join(' ')), cars = t.replace(/[^\wÀ-ÿ]/g, '').length;
    return t ? cars / CARS_ESTIMATION : 0;
  }
  function majEstimation(est) {
    const d = rep.duree_en, e = d ? (est - d) / d : 0;
    $('#b-raccourcir').classList.toggle('alerte', e > 0.15);     // texte trop long : la voix IA sonnerait précipitée
    $('#estimation').innerHTML = `Durée estimée du français : <b class="${classeEstimation(e)}">≈ ${fmt(est)}</b>
      pour ${fmt(d)} en anglais (${e >= 0 ? '+' : ''}${Math.round(e * 100)} %)`;
  }
  function texteChange() {
    const segs = segmentsSaisis();
    majEstimation(estimer(segs));
    $('#b-sauver-texte').disabled = segs.join('\u0000') === rep.fr_segments.map(s => s.texte).join('\u0000');
    bande = construireBande(rep, rep.fr_segments.map((s, k) => ({ debut: s.debut, texte: segs[k] })));
    dessinerRepos();
  }
  $('#b-sauver-texte').onclick = async () => {
    rep = await api(`/api/replique/${encodeURIComponent(nom)}/texte`, {
      method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ segments: segmentsSaisis() }) });
    $('#b-sauver-texte').disabled = true; $('#b-revenir').disabled = !rep.modifie;
    cacheListe = null; afficherSegments(); toast('Texte enregistré');
  };
  $('#b-revenir').onclick = async () => {
    if (!confirm('Revenir au texte officiel du jeu pour cette réplique ?')) return;
    rep = await api(`/api/replique/${encodeURIComponent(nom)}/texte`, {
      method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ revenir: true }) });
    $('#b-sauver-texte').disabled = true; $('#b-revenir').disabled = true;
    cacheListe = null; afficherSegments(); toast('Texte officiel rétabli');
  };

  /* ---- aide au raccourcissement (IA de texte locale) : remplit les champs, l'enregistrement reste manuel */
  $('#b-raccourcir').onclick = async () => {
    const b = $('#b-raccourcir'), zone = $('#propositions');
    b.disabled = true;
    zone.innerHTML = '<div class="aide" style="margin-top:8px">⏳ L\'IA de texte cherche des versions plus courtes… (la 1re fois, chargement : ~30 s)</div>';
    try {
      const r = await api(`/api/replique/${encodeURIComponent(nom)}/raccourcir`, { method: 'POST' });
      const d = r.duree_en;
      zone.innerHTML = `<div class="propositions">${r.propositions.map((p, i) => {
        const e = (p.estimation - d) / d;
        return `<div class="proposition"><div><span class="badge">${p.type === 'courte' ? 'plus courte' : p.type === 'legere' ? 'légère' : esc(p.type)}</span>
            <b class="${classeEstimation(e)}">≈ ${fmt(p.estimation)}</b> <span class="aide">pour ${fmt(d)} en anglais (${e >= 0 ? '+' : ''}${Math.round(e * 100)} %)</span></div>
          <div class="texte-prop">${p.segments.map(s => esc(s)).join(' <span class="aide">|</span> ')}</div>
          <div class="aide">${esc(p.explication)}</div>
          <button class="petit" data-i="${i}">Utiliser cette version</button></div>`;
      }).join('')}</div>
        <div class="aide">Actuel : ≈ ${fmt(r.estimation_actuelle)}. « Utiliser » remplit les champs : relis, retouche si besoin, puis 💾 Enregistrer le texte. Le texte officiel reste récupérable.</div>`;
      zone.onclick = e => {
        const x = e.target.closest('button[data-i]'); if (!x) return;
        const p = r.propositions[+x.dataset.i];
        $('#segments').querySelectorAll('textarea').forEach((ta, k) => { ta.value = p.segments[k]; });
        texteChange();
        toast('Proposition copiée dans les champs : relis puis 💾 Enregistrer le texte', 3500);
      };
    } catch (err) { zone.innerHTML = `<div class="aide mauvais" style="margin-top:8px">Erreur : ${esc(err.message)}</div>`; }
    b.disabled = false;
  };

  /* ---- notes */
  $('#notes').addEventListener('change', async e => {
    await api(`/api/replique/${encodeURIComponent(nom)}/notes`, {
      method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ notes: e.target.value }) });
    toast('Notes enregistrées');
  });

  /* ---- original anglais */
  async function chargerEN() {
    if (bufferEN) return bufferEN;
    await audio.init();
    const ab = await (await fetch('/audio/en/' + encodeURIComponent(nom))).arrayBuffer();
    bufferEN = await audio.ctx.decodeAudioData(ab);
    onde = pics(bufferEN);
    return bufferEN;
  }
  function dessinerRepos() {
    if (!session) dessinerBande($('#bande'), bande, -0.6, onde);
    dessinerOndeStatique($('#onde-en'), onde, rep, null);
  }
  $('#b-ecouter-en').onclick = async () => {
    await chargerEN();
    if (lecteurEN) { lecteurEN.stop(); lecteurEN = null; return; }
    const debut = audio.ctx.currentTime;
    lecteurEN = audio.jouer(bufferEN);
    $('#b-ecouter-en').textContent = '■ Arrêter';
    lecteurEN.onended = () => { lecteurEN = null; $('#b-ecouter-en').textContent = "▶ Écouter l'anglais"; cancelAnimationFrame(rafStatique); dessinerRepos(); };
    const anim = () => {
      const t = audio.ctx.currentTime - debut;
      dessinerOndeStatique($('#onde-en'), onde, rep, t);
      if (!session) dessinerBande($('#bande'), bande, t, onde);
      if (lecteurEN) rafStatique = requestAnimationFrame(anim);
    };
    anim();
  };

  /* ---- bande rythmo : enregistrement / répétition */
  $('#c-casque').onchange = e => { prefs.casque = e.target.checked; localStorage.setItem('prefs', JSON.stringify(prefs)); };

  async function demarrer(enregistrer) {
    if (session) return;
    try {
      await chargerEN();
      if (enregistrer) await audio.micro();
    } catch (err) {
      alert("Impossible d'accéder au micro : " + err.message); return;
    }
    const ctx = audio.ctx, T0 = ctx.currentTime + PRE_DECOMPTE, fin = (rep.duree_en || 5) + MARGE_FIN;
    [-1.5, -1.0, -0.5].forEach(d => audio.bip(T0 + d));
    const sources = [];
    if ($('#c-casque').checked) sources.push(audio.jouer(bufferEN, T0));
    session = { enregistrer, T0, fin, sources, raf: null, arret: false };
    if (enregistrer) audio.blocs = [];
    $('#b-enreg').classList.toggle('actif', enregistrer); $('#b-enreg').disabled = !enregistrer;
    $('#b-repeter').disabled = true; $('#b-stop').disabled = false;
    const etat = $('#etat-enreg');
    const anim = () => {
      const t = ctx.currentTime - T0;
      dessinerBande($('#bande'), bande, t, onde);
      etat.className = 'etat-enreg' + (enregistrer && t >= 0 ? ' rouge' : '');
      etat.textContent = t < 0 ? `Prêt… ${(-t).toFixed(1)} s` : (enregistrer ? `● Enregistrement ${t.toFixed(1)} s` : `▶ Répétition ${t.toFixed(1)} s`);
      if (t >= fin) { arreter(true); return; }
      session.raf = requestAnimationFrame(anim);
    };
    anim();
  }

  async function arreter(garder = true) {
    if (!session || session.arret) return;
    const s = session; s.arret = true;
    cancelAnimationFrame(s.raf);
    s.sources.forEach(x => { try { x.stop(); } catch (e) { } });
    const ctx = audio.ctx, tFin = ctx.currentTime;
    $('#b-enreg').classList.remove('actif'); $('#b-enreg').disabled = false;
    $('#b-repeter').disabled = false; $('#b-stop').disabled = true;
    if (s.enregistrer) {
      await new Promise(r => setTimeout(r, 150));         // derniers blocs du micro
      const blocs = audio.blocs; audio.blocs = null;
      if (garder && tFin > s.T0 + 0.3) {
        const sr = ctx.sampleRate, i0 = Math.round(s.T0 * sr), i1 = Math.round(tFin * sr);
        const sortie = new Float32Array(Math.max(0, i1 - i0));
        for (const b of blocs) {
          for (let j = 0; j < b.data.length; j++) {
            const k = b.frame + j - i0;
            if (k >= 0 && k < sortie.length) sortie[k] = b.data[j];
          }
        }
        $('#etat-enreg').textContent = 'Envoi de la prise…';
        try {
          const r = await fetch(`/api/replique/${encodeURIComponent(nom)}/prises`, { method: 'POST', body: encoderWav(sortie, sr) });
          if (!r.ok) throw new Error(await r.text());
          const p = await r.json();
          $('#etat-enreg').textContent = `Prise enregistrée (${fmt(p.duree)})`;
          rep = await api('/api/replique/' + encodeURIComponent(nom));
          cacheListe = null; afficherPrises();
        } catch (err) { $('#etat-enreg').textContent = 'Erreur : ' + err.message; }
      } else {
        $('#etat-enreg').textContent = 'Prise annulée';
      }
    } else {
      $('#etat-enreg').textContent = '';
    }
    session = null;
    dessinerRepos();
  }

  $('#b-enreg').onclick = () => (session ? arreter(true) : demarrer(true));
  $('#b-repeter').onclick = () => demarrer(false);
  $('#b-stop').onclick = () => arreter(true);

  /* ---- prises */
  let derniereLecture = null;
  function ecartHtml(fin) {
    const finEN = rep.fin_parole_en, dEN = rep.duree_en || 1;
    const ecart = fin != null && finEN != null ? (fin - finEN) / dEN : null;
    return `<span class="${ecart == null ? '' : classeEcart(ecart)}">${ecart == null ? '—' : (ecart >= 0 ? '+' : '') + Math.round(ecart * 100) + ' %'}</span>`;
  }
  function boutonValider(cle, libelle) {
    const on = rep.finale === cle;
    return on
      ? `<button class="petit valide" data-act="finale" data-cle="${cle}" title="Version finale de la réplique (cliquer pour annuler)">✅ Validée</button>`
      : `<button class="petit" data-act="finale" data-cle="${cle}" title="Choisir comme version finale de la réplique">✔ ${libelle}</button>`;
  }
  function ancienneVoix(v) {
    return v.voix_id != null && v.voix_id !== rep.voix_active
      ? ` <span class="badge ancienne" title="Faite avec une autre voix que « ${esc(rep.voix_active_nom)} » : ↻ pour la refaire, ou « Tout refaire » sur la page Voix">ancienne voix</span>` : '';
  }
  function lecteur(src) { return `<audio controls preload="none" src="${src}" style="height:30px;vertical-align:middle"></audio>`; }

  function afficherPrises() {
    const ps = rep.prises;
    if (!ps.length) { $('#liste-prises').innerHTML = '<div class="aide">Aucune prise pour l\'instant.</div>'; }
    else $('#liste-prises').innerHTML = `<table><thead><tr><th>#</th><th>Ta prise</th><th>Fin de parole</th><th>Écart</th>
      <th>Voix du narrateur (conversion)</th><th></th></tr></thead><tbody>${ps.map((p, i) => {
        const conv = rep.versions.find(v => v.type === 'conversion' && v.prise_id === p.id);
        const finale = rep.finale === `prise:${p.id}` || (conv && rep.finale === `version:${conv.id}`);
        return `<tr class="${finale ? 'finale' : ''}" data-id="${p.id}">
          <td>${i + 1}<div class="aide">${esc(p.cree_le.slice(11, 16))}</div></td>
          <td>${lecteur('/audio/prise/' + p.id)}
            <a class="aide" href="/audio/prise/${p.id}?brut=1" target="_blank" title="Enregistrement complet, avant la coupe automatique de la fin">original</a></td>
          <td>${fmt(p.fin_parole)}</td><td>${ecartHtml(p.fin_parole)}</td>
          <td>${conv ? `${lecteur('/audio/version/' + conv.id)}
                <button class="petit" data-act="convertir" title="Refaire la conversion (avec la voix du projet)">↻</button>${ancienneVoix(conv)}`
                : `<button class="petit" data-act="convertir">🔄 Convertir</button>`}</td>
          <td class="actions">${
            rep.finale === `prise:${p.id}` ? boutonValider(`prise:${p.id}`, '')          // ancienne validation de la prise brute
            : conv ? boutonValider(`version:${conv.id}`, 'Valider la conversion')
            : boutonValider(`prise:${p.id}`, 'Valider la prise')}
            <button class="petit" data-act="suppr" title="Supprimer la prise (et sa conversion)">🗑</button></td></tr>`;
      }).join('')}</tbody></table>`;
    afficherIA();
    brancherLecteurs();
  }

  function afficherIA() {
    const vs = rep.versions.filter(v => v.type === 'ia');
    $('#liste-ia').innerHTML = !vs.length ? '<div class="aide">Aucune version IA pour l\'instant.</div>' :
      `<table><thead><tr><th>Écoute</th><th>Émotion</th><th>Vitesse</th><th>Durée</th><th>Écart</th><th>Texte utilisé</th><th></th></tr></thead><tbody>${
      vs.map(v => `<tr class="${rep.finale === 'version:' + v.id ? 'finale' : ''}" data-vid="${v.id}">
        <td>${lecteur('/audio/version/' + v.id)}</td>
        <td>${esc(EMOTIONS_IA[v.emotion] || v.emotion)}${ancienneVoix(v)}</td><td>×${(v.vitesse || 1).toFixed(2)}</td>
        <td>${fmt(v.duree)}</td><td>${ecartHtml(v.fin_parole)}</td>
        <td class="aide" style="max-width:360px">${esc(nettoyer(v.texte_fr))}</td>
        <td class="actions">${boutonValider('version:' + v.id, 'Valider')}
          <button class="petit" data-act="suppr-v" title="Supprimer cette version IA">🗑</button></td></tr>`).join('')}</tbody></table>`;
  }

  function brancherLecteurs() {
    document.querySelectorAll('.prises audio').forEach(a => a.addEventListener('play', () => {
      if (derniereLecture && derniereLecture !== a) derniereLecture.pause();
      derniereLecture = a;
    }));
  }

  async function recharger() {
    rep = await api('/api/replique/' + encodeURIComponent(nom));
    afficherPrises();
    cacheListe = await api('/api/repliques');      // met à jour la progression (validées) en haut de page
    majProgression(cacheListe);
  }

  async function actionVersion(e) {
    const b = e.target.closest('button'); if (!b) return;
    const act = b.dataset.act;
    try {
      if (act === 'finale') {
        const cle = b.dataset.cle;
        await api(`/api/replique/${encodeURIComponent(nom)}/finale`, {
          method: 'PUT', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ finale: rep.finale === cle ? null : cle }) });
      } else if (act === 'suppr') {
        if (!confirm('Supprimer cette prise et sa conversion ? (déplacées dans Studio_donnees\\corbeille)')) return;
        await api('/api/prise/' + b.closest('tr').dataset.id, { method: 'DELETE' });
      } else if (act === 'suppr-v') {
        if (!confirm('Supprimer cette version IA ? (déplacée dans Studio_donnees\\corbeille)')) return;
        await api('/api/version/' + b.closest('tr').dataset.vid, { method: 'DELETE' });
      } else if (act === 'convertir') {
        const td = b.closest('td'), id = b.closest('tr').dataset.id;
        td.innerHTML = '<span class="aide">⏳ Conversion… (la 1re fois, chargement du modèle : ~20 s)</span>';
        await api(`/api/prise/${id}/convertir`, { method: 'POST' });
        toast('Conversion terminée');
      } else return;
    } catch (err) { alert('Erreur : ' + err.message); }
    await recharger();
  }
  $('#liste-prises').onclick = actionVersion;
  $('#liste-ia').onclick = actionVersion;

  $('#b-ia').onclick = async () => {
    const b = $('#b-ia'), emo = $('#s-emotion').value;
    b.disabled = true; $('#etat-ia').textContent = '⏳ Génération… (la 1re fois, chargement du modèle : ~20 s)';
    try {
      await api(`/api/replique/${encodeURIComponent(nom)}/ia`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ emotion: emo }) });
      $('#etat-ia').textContent = '';
      await recharger();
    } catch (err) { $('#etat-ia').textContent = 'Erreur : ' + err.message; }
    b.disabled = false;
  };

  /* ---- navigation et clavier */
  const aller = n => { if (n) location.hash = '#/r/' + encodeURIComponent(n); };
  $('#b-prec').onclick = () => aller(rep.precedente);
  $('#b-suiv').onclick = () => aller(rep.suivante);
  const clavier = e => {
    if (e.target.closest('textarea, input, select')) return;
    if (e.code === 'Space') { e.preventDefault(); session ? arreter(true) : demarrer(true); }
    else if (e.code === 'Escape') { if (session) arreter(false); }
    else if (e.code === 'KeyR') {
      const a = [...$('#liste-prises').querySelectorAll('tr[data-id] td:nth-child(2) audio')].pop();
      if (a) { a.currentTime = 0; a.play(); }
    }
    else if (e.code === 'ArrowRight' && !session) aller(rep.suivante);
    else if (e.code === 'ArrowLeft' && !session) aller(rep.precedente);
  };
  document.addEventListener('keydown', clavier);
  const redim = () => dessinerRepos();
  window.addEventListener('resize', redim);
  nettoyagePage = () => {
    document.removeEventListener('keydown', clavier);
    window.removeEventListener('resize', redim);
    if (session) arreter(false);
    if (lecteurEN) { try { lecteurEN.stop(); } catch (e) { } }
    cancelAnimationFrame(rafStatique);
  };

  afficherSegments();
  afficherPrises();
  // forme d'onde anglaise dès que possible (le décodage audio demande un AudioContext)
  chargerEN().then(dessinerRepos).catch(() => { });
}

/* ------------------------------------------------------------------ écran 3 : voix du narrateur (#/voix)
   Créer des voix candidates INVENTÉES (description -> Qwen VoiceDesign), les tester sur des répliques témoins,
   choisir celle du projet, supprimer ce qui ne plaît pas, refaire les versions avec la nouvelle voix. */
const EXEMPLES_VOIX = [
  ['Grave et posé', "Voix d'homme d'une cinquantaine d'années, très grave et chaude, posée et élégante, ton de narrateur de documentaire, légèrement ironique et pince-sans-rire, diction claire."],
  ['Pince-sans-rire', 'Narrateur raffiné, voix de baryton grave et veloutée, débit lent, ton calme et légèrement condescendant, humour très sec, diction impeccable.'],
  ['Conteur théâtral', 'Voix masculine mûre et profonde, timbre un peu rauque, conteur chaleureux mais moqueur, articulation théâtrale, rythme posé.'],
];
function fmtTaille(o) { return (o / 1048576).toFixed(1).replace('.', ',') + ' Mo'; }
function fmtDuree(s) { return s < 90 ? `${Math.round(s)} s` : s < 5400 ? `${Math.round(s / 60)} min` : `${(s / 3600).toFixed(1).replace('.', ',')} h`; }

async function pageVoix() {
  const app = $('#app');
  let donnees = null, suivi = null, fini = false;
  app.innerHTML = `
    <div class="entete"><a href="#/">← Liste</a><h1>Voix du narrateur</h1>
      <span class="aide">Voix inventées à partir d'une description (Qwen3-TTS VoiceDesign) : jamais de clonage d'une vraie personne.</span></div>
    <div class="bloc" id="projet">Chargement…</div>
    <div class="bloc">
      <h2>Créer des voix candidates <span class="droite aide">Chaque création donne des voix un peu différentes, même avec la même description</span></h2>
      <div class="form-voix">
        <input type="text" id="v-nom" placeholder="Nom (ex. « Grave 2 »)">
        <textarea id="v-desc" rows="3" placeholder="Décris la voix : âge, timbre, ton, débit, caractère… (en français ou en anglais)"></textarea>
        <div class="exemples aide">Exemples : ${EXEMPLES_VOIX.map(([t], i) => `<button class="petit" data-ex="${i}">${esc(t)}</button>`).join('')}</div>
        <div class="ligne-ctrl" style="margin:0">
          <label>Nombre de voix <select id="v-nombre">${[1, 2, 3, 4].map(n => `<option ${n === 3 ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
          <label><input type="checkbox" id="v-tester" checked> tester tout de suite sur les répliques témoins</label>
          <button class="principal" id="v-creer">✨ Créer</button>
          <span class="aide" id="v-estim"></span>
        </div>
      </div>
      <div id="taches"></div>
    </div>
    <div class="bloc"><h2>Comparer <span class="droite aide">Écoute ligne par ligne · « ta prise convertie » = ton enregistrement transformé avec chaque voix</span></h2>
      <div class="comparer" id="comparer"></div></div>
    <div class="bloc" id="disque"></div>`;

  $('.exemples').onclick = e => { const b = e.target.closest('button'); if (b) $('#v-desc').value = EXEMPLES_VOIX[b.dataset.ex][1]; };
  $('#v-creer').onclick = async () => {
    try {
      const t = await api('/api/voix/creer', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nom: $('#v-nom').value, description: $('#v-desc').value, nombre: +$('#v-nombre').value, tester: $('#v-tester').checked }) });
      suivre(t);
    } catch (err) { alert('Erreur : ' + err.message); }
  };

  function suivre(t) {
    clearTimeout(suivi);
    const occupe = t.etat === 'en_cours';
    const pct = t.total ? Math.round(100 * t.fait / t.total) : 0;
    $('#taches').innerHTML = `<div class="tache ${t.etat === 'erreur' ? 'erreur' : ''}">
      ${occupe ? '⏳' : t.etat === 'erreur' ? '❌' : '✅'} ${esc(t.message)}
      ${occupe && t.total ? `<div class="jauge"><div style="width:${pct}%"></div></div>` : ''}
      ${occupe ? `<span class="aide">Tu peux écouter pendant ce temps. Démarré il y a ${fmtDuree(Date.now() / 1000 - t.debut)}.</span>` : ''}</div>`;
    document.querySelectorAll('#v-creer, #comparer button, #projet button').forEach(b => { b.disabled = occupe; });
    if (occupe && !fini) suivi = setTimeout(async () => {
      try {
        const n = await api('/api/tache/' + t.id);
        if (n.fait !== t.fait || n.etat !== 'en_cours') await charger(false);
        suivre(n);
      } catch (e) { suivi = setTimeout(() => suivre(t), 3000); }
    }, 1500);
  }

  async function charger(reprendre = true) {
    donnees = await api('/api/voix');
    dessiner();
    if (reprendre && donnees.taches.length) suivre(donnees.taches[donnees.taches.length - 1]);
  }

  function lecteurV(src) { return `<audio controls preload="none" src="${src}" style="height:30px;vertical-align:middle;max-width:240px"></audio>`; }

  function dessiner() {
    const d = donnees, active = d.voix.find(v => v.active);
    const ordre = [active, ...d.voix.filter(v => !v.active).reverse()];
    const nbTests = d.temoins.filter(t => t.type === 'ia' || t.prise_id).length;
    $('#v-estim').textContent = `≈ 1 min par voix${$('#v-tester').checked ? `, plus ≈ ${Math.ceil(nbTests * 20 / 60)} min de tests par voix` : ''}`;
    $('#projet').innerHTML = `<h2>Voix du projet</h2>
      <div class="ligne-ctrl" style="margin:0"><b style="font-size:17px">${esc(active.nom)}</b>
        ${lecteurV('/audio/voix/' + active.id)}<span class="aide">utilisée pour toutes les conversions et versions IA</span></div>
      ${d.a_refaire ? `<div class="ligne-ctrl"><span class="badge ancienne">${d.a_refaire} version(s) faite(s) avec une autre voix</span>
          <span class="aide">dont ${d.a_refaire_validees} validée(s)</span>
          <button id="v-refaire">🔁 Tout refaire avec « ${esc(active.nom)} » (≈ ${fmtDuree(d.estimation_refaire_s)})</button></div>`
        : '<div class="aide" style="margin-top:8px">Toutes les versions sont faites avec cette voix.</div>'}`;
    const r = $('#v-refaire');
    if (r) r.onclick = async () => {
      if (!confirm(`Refaire ${d.a_refaire} version(s) avec « ${active.nom} » ?\n\nDurée estimée : ${fmtDuree(d.estimation_refaire_s)} (carte graphique occupée pendant ce temps).\n` +
        'Tes prises ne bougent pas. Les anciennes versions vont dans la corbeille ; les validations suivent la nouvelle version.')) return;
      try { suivre(await api('/api/voix/refaire', { method: 'POST' })); } catch (err) { alert('Erreur : ' + err.message); }
    };

    const cellule = (v, t) => {
      const x = v.tests[t.cle];
      if (!x) return t.type === 'conversion' && !t.prise_id ? '<span class="aide">(pas de prise enregistrée)</span>' : '<span class="aide">—</span>';
      const e = t.duree_en && x.fin_parole != null ? (x.fin_parole - t.duree_en) / t.duree_en : null;
      return `${lecteurV('/audio/voix_test/' + x.id)}<div class="aide">${fmt(x.duree)}${e == null ? '' :
        ` · <span class="${classeEstimation(e)}">${e >= 0 ? '+' : ''}${Math.round(e * 100)} %</span> vs anglais`}</div>`;
    };
    const cls = v => `voix ${v.active ? 'active' : ''}`;
    $('#comparer').innerHTML = `<table><thead><tr><th>Réplique témoin</th>${ordre.map(v => {
        const aTests = Object.keys(v.tests).length > 0;
        return `<th class="${cls(v)}" data-vid="${v.id}">
        <input class="nom-voix" value="${esc(v.nom)}" title="Renommer">
        <div class="desc" title="Description donnée à VoiceDesign">${esc(v.description || '')}</div>
        <textarea class="note" placeholder="Ton avis…">${esc(v.note || '')}</textarea>
        <div class="boutons">
          ${v.active ? '<span class="badge" style="color:#b8e6bb;border-color:var(--vert)">✅ Voix du projet</span>'
            : '<button class="petit" data-act="activer">★ Choisir pour le projet</button>'}
          <button class="petit" data-act="tester">${aTests ? '↻ Refaire les tests' : '🧪 Tester'}</button>
          ${aTests && !v.active ? '<button class="petit" data-act="effacer-tests" title="Effacer les tests de cette voix (refaisables)">🧹</button>' : ''}
          ${v.active ? '' : '<button class="petit" data-act="supprimer" title="Supprimer définitivement cette voix">🗑</button>'}
        </div>
        <div class="aide">${fmtTaille(v.taille)}${v.nb_versions ? ` · ${v.nb_versions} version(s) faite(s) avec` : ''}</div></th>`;
      }).join('')}</tr></thead><tbody>
      <tr><td class="temoin"><b>Échantillon de référence</b><div class="aide">La phrase qui définit la voix (non utilisée en jeu)</div></td>
        ${ordre.map(v => `<td class="${cls(v)}">${lecteurV('/audio/voix/' + v.id)}</td>`).join('')}</tr>
      ${d.temoins.map(t => `<tr><td class="temoin"><span class="badge">${t.type === 'ia' ? 'IA · ' + esc(EMOTIONS_IA[t.emotion] || t.emotion) : 'Ta prise convertie'}</span>
          <a href="#/r/${encodeURIComponent(t.nom)}" class="cle">${esc(t.nom.replace(/^voice_/, ''))}</a>
          <div>${esc(t.texte)}</div>
          <div class="ligne-ctrl" style="margin-top:4px">${lecteurV('/audio/en/' + encodeURIComponent(t.nom))}<span class="aide">anglais · ${fmt(t.duree_en)}</span></div></td>
        ${ordre.map(v => `<td class="${cls(v)}">${cellule(v, t)}</td>`).join('')}</tr>`).join('')}
      </tbody></table>`;

    $('#disque').innerHTML = `<h2>Espace disque</h2><div class="ligne-ctrl" style="margin:0">
      <span>Bibliothèque de voix : <b>${fmtTaille(d.taille_bibliotheque)}</b></span>
      <span>Corbeille (prises et versions supprimées) : <b>${fmtTaille(d.taille_corbeille)}</b></span>
      <button id="v-corbeille" ${d.taille_corbeille ? '' : 'disabled'}>🗑 Vider la corbeille</button></div>`;
    $('#v-corbeille').onclick = async () => {
      if (!confirm(`Vider la corbeille (${fmtTaille(d.taille_corbeille)}) ?\n\nLes prises et versions supprimées seront effacées DÉFINITIVEMENT.`)) return;
      const x = await api('/api/corbeille', { method: 'DELETE' });
      toast(`${fmtTaille(x.libere)} libérés`); charger(false);
    };

    let enCours = null;     // une seule lecture à la fois
    app.querySelectorAll('audio').forEach(a => a.addEventListener('play', () => { if (enCours && enCours !== a) enCours.pause(); enCours = a; }));
  }

  $('#v-tester').onchange = () => donnees && dessiner();
  $('#comparer').addEventListener('change', async e => {
    const th = e.target.closest('th[data-vid]'); if (!th) return;
    const champ = e.target.classList.contains('nom-voix') ? 'nom' : e.target.classList.contains('note') ? 'note' : null;
    if (!champ) return;
    await api('/api/voix/' + th.dataset.vid, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ [champ]: e.target.value }) });
    toast(champ === 'nom' ? 'Nom enregistré' : 'Avis enregistré');
    const v = donnees.voix.find(x => x.id === +th.dataset.vid); if (v) v[champ] = e.target.value;
  });
  $('#comparer').addEventListener('click', async e => {
    const b = e.target.closest('button[data-act]'); if (!b) return;
    const vid = +b.closest('th').dataset.vid, v = donnees.voix.find(x => x.id === vid);
    try {
      if (b.dataset.act === 'tester') suivre(await api(`/api/voix/${vid}/tester`, { method: 'POST' }));
      else if (b.dataset.act === 'effacer-tests') { await api(`/api/voix/${vid}/tests`, { method: 'DELETE' }); await charger(false); }
      else if (b.dataset.act === 'supprimer') {
        if (!confirm(`Supprimer DÉFINITIVEMENT la voix « ${v.nom} » (référence et tests, ${fmtTaille(v.taille)}) ?\n\nCe n'est pas récupérable.` +
          (v.nb_versions ? `\n${v.nb_versions} version(s) faite(s) avec elle gardent leur son, mais ne pourront plus être refaites avec cette voix.` : ''))) return;
        await api('/api/voix/' + vid, { method: 'DELETE' }); toast('Voix supprimée'); await charger(false);
      } else if (b.dataset.act === 'activer') {
        const autres = donnees.voix.filter(x => x.id !== vid).reduce((s, x) => s + x.nb_versions, 0);
        if (!confirm(`Choisir « ${v.nom} » comme voix du narrateur pour tout le projet ?` +
          (autres ? `\n\nLes ${autres} version(s) déjà faites restent telles quelles, marquées « ancienne voix » : tu pourras les refaire d'un clic (« Tout refaire »).` : ''))) return;
        donnees = await api(`/api/voix/${vid}/activer`, { method: 'POST' }); dessiner(); toast('Voix du projet changée');
      }
    } catch (err) { alert('Erreur : ' + err.message); }
  });

  nettoyagePage = () => { fini = true; clearTimeout(suivi); };
  await charger();
}
