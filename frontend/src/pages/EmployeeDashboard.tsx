import { useEffect, useMemo, useRef, useState } from 'react'
import { Navigate } from 'react-router-dom'
import './employee-dashboard.css'
import bodyHtml from './employee-dashboard.body'
import scriptSource from './employee-dashboard.script'
import { useApi } from '../hooks/useApi'
import { usePermissions } from '../hooks/usePermissions'

const bodyMarkup = bodyHtml
  .replace(
    '<span class="fb-section-title">Channel</span>',
    '<span class="fb-section-title with-hint">Channel <span class="shortcut-cluster"><span class="kbd">←</span><span class="kbd">→</span></span></span>',
  )
  .replace(
    '<span class="fb-section-title">Status</span>',
    '<span class="fb-section-title with-hint">Status <span class="shortcut-cluster"><span class="kbd">←</span><span class="kbd">→</span></span></span>',
  )
  .replace(
    '<input id="searchIn" placeholder="Search name, plate, phone, reason, or keyword..."/>',
    '<input id="searchIn" placeholder="Search name, plate, phone, reason, or keyword..."/><span class="search-shortcuts"><span class="kbd">/</span><span class="kbd">⌘K</span></span>',
  )
  .replace(
    '<span class="fb-section-title">Filter</span>',
    '<span class="fb-section-title with-hint">Filter <span class="shortcut-cluster"><span class="kbd">←</span><span class="kbd">→</span></span></span>',
  )
  .replace(
    '<span class="fb-section-title">Sort</span>',
    '<span class="fb-section-title with-hint">Sort <span class="shortcut-cluster"><span class="kbd">←</span><span class="kbd">→</span></span></span>',
  )

type QueueStatus = 'open' | 'resolved' | 'ignored'

type QueueCustomer = {
  id: string | null
  displayName: string
  phone: string | null
  email?: string | null
}

type QueueVehicle = {
  plate?: string | null
  make?: string | null
  model?: string | null
  year?: number | null
  vin?: string | null
}

type QueueAssignee = {
  id: string
  displayName?: string | null
  email: string
}

type QueueTranscriptTurn = {
  t: string
  spk: 'customer' | 'ai' | 'agent'
  text: string
  hi?: boolean
}

type QueueHistoryItem = {
  id: string
  channel: 'call'
  title: string
  summary?: string | null
  status?: string | null
  occurredAt?: string | null
  current: boolean
}

type QueueItem = {
  id: string
  sourceType: string
  sourceId: string
  status: QueueStatus
  urgent: boolean
  priority: string
  department?: string | null
  reason?: string | null
  summary?: string | null
  sentiment?: string | null
  signals: string[]
  aiBullets: string[]
  recommendedAction?: string | null
  openedAt: string
  assignedAt?: string | null
  customer: QueueCustomer
  vehicle?: QueueVehicle | null
  assignee?: QueueAssignee | null
}

type QueueDetail = QueueItem & {
  call?: {
    transcript: QueueTranscriptTurn[]
    transcriptText?: string | null
    recordingUrlExternal?: string | null
  } | null
  history: QueueHistoryItem[]
}

type DashboardItem = {
  id: number
  queueItemId: string
  channel: 'call'
  reason: string
  urgent: boolean
  customer: string
  phone: string
  vehicle: {
    plate: string
    make: string
    model: string
    year: number | string
    vin: string
    mileage: string
    ownerSince: string
    warranty: string
  }
  sentiment: 'pos' | 'neu' | 'neg'
  dept: string
  assignee: string | null
  time: string
  dateLabel: string
  sortKey: number
  summary: string
  signals: string[]
  aiBullets: string[]
  audioUrl: string
  transcript: QueueTranscriptTurn[]
  history: Array<{
    date: string
    channel: 'call'
    title: string
    snip: string
    outcome: 'pending' | 'resolved' | 'unresolved' | 'missed'
    current?: boolean
  }>
  serviceHistory: Array<{
    date: string
    title: string
    tag: string
    tagType?: string
    meta: string
    current?: boolean
  }>
}

export default function EmployeeDashboard() {
  const ref = useRef<HTMLDivElement>(null)
  const { request } = useApi()
  const { can, isLoading: permsLoading } = usePermissions()
  const allowed = can('queue:view')
  const [items, setItems] = useState<DashboardItem[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!allowed) return
    let cancelled = false

    async function loadQueue() {
      try {
        setError(null)
        const queueItems = await request<QueueItem[]>('/queue')
        const details = await Promise.all(
          queueItems.map((item) => request<QueueDetail>(`/queue/${item.id}`)),
        )
        if (!cancelled) {
          setItems(details.map(toDashboardItem))
        }
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : 'Unable to load queue')
          setItems([])
        }
      }
    }

    void loadQueue()
    return () => {
      cancelled = true
    }
  }, [request, allowed])

  const hydratedScript = useMemo(() => {
    if (!items) return null
    return scriptSource
      .replace(
        /const data = \[[\s\S]*?\];\n\n\/\/ ==================== STATE/,
        `const data = ${JSON.stringify(items)};\n\n// ==================== STATE`,
      )
      .replace(
        '<div class="card ${urg} ${sel} ${status}" data-id="${d.id}">',
        '<div class="card ${urg} ${sel} ${status}" data-id="${d.id}" role="button" tabindex="0">',
      )
      .replace(
        '<span>${items.length} ${statusLabel} · sorted ${state.sort}</span>',
        '<span>${items.length} ${statusLabel} · sorted ${state.sort} <span class="queue-nav-hint"><span class="kbd">↑</span><span class="kbd">↓</span></span></span>',
      )
      .replace(
        '<button class="d-close" title="Close (Esc)">✕ Close</button>',
        '<button class="d-close" title="Close (Esc)">✕ Close <span class="key-hint">Esc</span></button>',
      )
      .replace(
        "${status === 'open' ? '<button class=\"btn success\" data-act=\"resolve\">✓ Resolve</button><button class=\"btn muted\" data-act=\"ignore\">⊘ Ignore</button>' : '<button class=\"btn\" data-act=\"reopen\">↻ Reopen</button>'}",
        "${status === 'open' ? '<button class=\"btn success\" data-act=\"resolve\">✓ Resolve <span class=\"key-hint\">R</span></button><button class=\"btn muted\" data-act=\"ignore\">⊘ Ignore <span class=\"key-hint\">I</span></button>' : '<button class=\"btn\" data-act=\"reopen\">↻ Reopen <span class=\"key-hint\">U</span></button>'}",
      )
      .replace(
        '<button class="tab ${state.tab===\'vehicle\'?\'active\':\'\'}" data-tab="vehicle">Vehicle & service</button>\n    </div>',
        '<button class="tab ${state.tab===\'vehicle\'?\'active\':\'\'}" data-tab="vehicle">Vehicle & service</button>\n      <span class="tabs-keyhint"><span class="kbd">←</span><span class="kbd">→</span></span>\n    </div>',
      )
      .split('<button class="play-btn" onclick="togglePlay(this)">▶</button>')
      .join(
        '<button class="play-btn" onclick="togglePlay(this)" aria-label="Play call recording">${playIcon()}</button>',
      )
      .replace(
        '<div class="player">',
        '<div class="player" data-audio-url="${d.audioUrl||\'\'}">',
      )
      .replace(
        "<span id=\"progTime\">0:00 / 0:${(d.transcript.length*10).toString().padStart(2,'0')}</span>",
        "<span id=\"progTime\">0:00 / ${formatAudioTime(Math.max(1,d.transcript.length)*10)}</span><button class=\"audio-speed\" type=\"button\" title=\"Playback speed\" onclick=\"cycleAudioSpeed(this)\">1x</button>",
      )
      .split("?'AI Agent':'Human'")
      .join("?'AI Agent':'Agent'")
      .split("?'Customer':t.spk==='ai'?'AI':'Human'")
      .join("?'Customer':t.spk==='ai'?'AI':'Agent'")
      .replace('d.transcript.map(t =>', 'd.transcript.map((t, idx) =>')
      .replace(
        "<div class=\"t-time\">${t.t}</div>\n            <div class=\"t-spk ${t.spk}\">${t.spk==='customer'?'Customer':t.spk==='ai'?'AI Agent':'Agent'}</div>",
        "<div class=\"t-jump\"><button class=\"turn-play\" type=\"button\" onclick=\"seekTranscriptTurn(this)\" data-seek=\"${turnSeekSeconds(t.t,d.transcript,idx)}\" aria-label=\"Play from ${formatAudioTime(turnSeekSeconds(t.t,d.transcript,idx))}\">${playIcon()}</button><span>${formatAudioTime(turnSeekSeconds(t.t,d.transcript,idx))}</span></div>\n            <div class=\"t-spk ${t.spk}\">${t.spk==='customer'?'Customer':t.spk==='ai'?'AI Agent':'Agent'}</div>",
      )
      .replace(
        "<div class=\"turn\">\n            <div class=\"t-jump\">",
        "<div class=\"turn\" data-turn-start=\"${turnSeekSeconds(t.t,d.transcript,idx)}\">\n            <div class=\"t-jump\">",
      )
      .replace(
        /function togglePlay\(btn\)\{[\s\S]*?\n\}/,
        `window.togglePlay = function togglePlay(btn){
  const player = btn.closest('.player');
  const audioUrl = player?.dataset?.audioUrl;
  const fill = player?.querySelector('.progress-fill');
  const time = player?.querySelector('#progTime, .he-dur');
  const progress = player?.querySelector('.progress');
  const speed = player?.querySelector('.audio-speed');
  if(!audioUrl){
    const playing = btn.dataset.playing !== 'true';
    setPlayButtonState(btn, playing);
    if(!fill) return;
    const cur = parseInt(fill.style.width||'0',10);
    if(playing){
      let p = cur;
      btn._iv = setInterval(() => {
        p = Math.min(100, p+4);
        fill.style.width = p+'%';
        if(p>=100){ clearInterval(btn._iv); setPlayButtonState(btn, false); }
      }, 200);
    } else {
      clearInterval(btn._iv);
    }
    return;
  }
  if(!btn._audio){
    btn._audio = new Audio(audioUrl);
    btn._audio.preload = 'metadata';
    btn._audio.playbackRate = speed ? parseFloat(speed.dataset.speed || '1') : 1;
    if(progress && !progress._seekBound){
      progress._seekBound = true;
      progress.style.cursor = 'pointer';
      progress.addEventListener('click', (event) => {
        const duration = btn._audio.duration || 0;
        if(!duration) return;
        const rect = progress.getBoundingClientRect();
        const pct = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
        btn._audio.currentTime = pct * duration;
      });
    }
    if(speed && !speed._speedBound){
      speed._speedBound = true;
      speed.addEventListener('click', () => {
        if(btn._audio) btn._audio.playbackRate = parseFloat(speed.dataset.speed || '1');
      });
    }
    btn._audio.addEventListener('timeupdate', () => {
      const duration = btn._audio.duration || 0;
      const current = btn._audio.currentTime || 0;
      if(fill && duration) fill.style.width = Math.min(100, (current / duration) * 100) + '%';
      if(time) time.textContent = formatAudioTime(current) + ' / ' + (duration ? formatAudioTime(duration) : '—:—');
      updateActiveTranscriptTurn(player, current);
    });
    btn._audio.addEventListener('ended', () => {
      setPlayButtonState(btn, false);
      if(fill) fill.style.width = '100%';
      clearActiveTranscriptTurn(player);
    });
    btn._audio.addEventListener('loadedmetadata', () => {
      if(time) time.textContent = '0:00 / ' + formatAudioTime(btn._audio.duration || 0);
    });
  }
  if(btn._audio.paused){
    document.querySelectorAll('.play-btn').forEach(other => {
      if(other !== btn && other._audio){
        other._audio.pause();
        setPlayButtonState(other, false);
        clearActiveTranscriptTurn(other.closest('.player'));
      }
    });
    btn._audio.play().then(() => { setPlayButtonState(btn, true); }).catch(() => { setPlayButtonState(btn, false); });
  } else {
    btn._audio.pause();
    setPlayButtonState(btn, false);
    clearActiveTranscriptTurn(player);
  }
}

window.cycleAudioSpeed = function cycleAudioSpeed(btn){
  const speeds = [1, 1.25, 1.5, 1.75];
  const current = parseFloat(btn.dataset.speed || '1');
  const index = speeds.indexOf(current);
  const next = speeds[(index + 1) % speeds.length];
  btn.dataset.speed = String(next);
  btn.textContent = next + 'x';
  const player = btn.closest('.player');
  const play = player?.querySelector('.play-btn');
  if(play && play._audio) play._audio.playbackRate = next;
}

window.seekTranscriptTurn = function seekTranscriptTurn(btn){
  const panel = btn.closest('.panel');
  const play = panel?.querySelector('.player .play-btn');
  const seconds = parseFloat(btn.dataset.seek || '0');
  if(!play || !Number.isFinite(seconds)) return;
  if(!play._audio) window.togglePlay(play);
  const seek = () => {
    if(!play._audio) return;
    const duration = play._audio.duration || 0;
    play._audio.currentTime = duration ? Math.min(seconds, duration) : seconds;
    updateActiveTranscriptTurn(play.closest('.player'), play._audio.currentTime || seconds);
    if(play._audio.paused){
      play._audio.play().then(() => setPlayButtonState(play, true)).catch(() => setPlayButtonState(play, false));
    } else {
      setPlayButtonState(play, true);
    }
  };
  if(play._audio && Number.isFinite(play._audio.duration) && play._audio.duration > 0) seek();
  else if(play._audio) play._audio.addEventListener('loadedmetadata', seek, {once:true});
}

function turnSeekSeconds(value, turns, index){
  const fallback = Math.max(0, index || 0) * 10;
  if(value === undefined || value === null || value === '') return fallback;
  const raw = String(value).trim();
  if(/^\\d+(\\.\\d+)?$/.test(raw)) return Math.max(0, Number(raw));
  const parts = raw.split(':').map(part => Number(part));
  if(parts.some(part => Number.isNaN(part))) return fallback;
  if(parts.length === 2) return Math.max(0, parts[0] * 60 + parts[1]);
  if(parts.length === 3){
    const current = parts[0] * 3600 + parts[1] * 60 + parts[2];
    const firstRaw = turns && turns[0] && turns[0].t ? String(turns[0].t).trim() : '';
    const firstParts = firstRaw.split(':').map(part => Number(part));
    if(firstParts.length === 3 && firstParts.every(part => !Number.isNaN(part))){
      const first = firstParts[0] * 3600 + firstParts[1] * 60 + firstParts[2];
      return Math.max(0, current - first);
    }
    return Math.max(0, current);
  }
  return fallback;
}

function updateActiveTranscriptTurn(player, current){
  const panel = player?.closest('.panel');
  if(!panel) return;
  const turns = Array.from(panel.querySelectorAll('.turn[data-turn-start]'));
  if(!turns.length) return;
  let active = null;
  for(const turn of turns){
    const start = parseFloat(turn.dataset.turnStart || '');
    if(!Number.isFinite(start)) continue;
    if(start <= current + 0.25) active = turn;
    else break;
  }
  clearActiveTranscriptTurn(player);
  if(active){
    active.classList.add('playing');
    const jump = active.querySelector('.turn-play');
    if(jump) jump.setAttribute('aria-current', 'true');
  }
}

function clearActiveTranscriptTurn(player){
  const panel = player?.closest('.panel');
  if(!panel) return;
  panel.querySelectorAll('.turn.playing').forEach(turn => turn.classList.remove('playing'));
  panel.querySelectorAll('.turn-play[aria-current="true"]').forEach(btn => btn.removeAttribute('aria-current'));
}

function playIcon(){
  return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.75v12.5c0 .72.78 1.17 1.4.8l10.2-6.25a.93.93 0 0 0 0-1.6L9.4 4.95a.93.93 0 0 0-1.4.8z"/></svg>';
}

function pauseIcon(){
  return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7.25 5.5h3.2v13h-3.2zM13.55 5.5h3.2v13h-3.2z"/></svg>';
}

function setPlayButtonState(btn, isPlaying){
  btn.dataset.playing = isPlaying ? 'true' : 'false';
  btn.setAttribute('aria-label', isPlaying ? 'Pause call recording' : 'Play call recording');
  btn.innerHTML = isPlaying ? pauseIcon() : playIcon();
}

function formatAudioTime(seconds){
  if(!Number.isFinite(seconds) || seconds < 0) return '0:00';
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60).toString().padStart(2,'0');
  return m + ':' + s;
}`,
      )
      .replace(
        /document\.addEventListener\('keydown', \(e\) => \{[\s\S]*?\n\}\);/,
        `if(globalThis.__ottoQueueKeydownCleanup) globalThis.__ottoQueueKeydownCleanup();

const queueKeydownHandler = (e) => {
  const active = globalThis.document.activeElement;
  const tag = active?.tagName;
  const isTextInput = tag === 'INPUT' || tag === 'TEXTAREA' || active?.isContentEditable;
  const isSelect = tag === 'SELECT';
  const isLeft = e.key === 'ArrowLeft' || e.key === 'h';
  const isRight = e.key === 'ArrowRight' || e.key === 'l';
  const isUp = e.key === 'ArrowUp' || e.key === 'k';
  const isDown = e.key === 'ArrowDown' || e.key === 'j';

  if(!isTextInput && (e.key === '/' || ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k'))){
    e.preventDefault();
    focusSearch();
    return;
  }

  if(e.key === 'Escape'){ closeDetail(); return; }
  if(root.querySelector('.modal-overlay')) return;
  if(isTextInput) return;

  if((e.key === 'Enter' || e.key === ' ') && active?.closest('.card')){
    e.preventDefault();
    const card = active.closest('.card');
    state.selectedId = parseInt(card.dataset.id, 10);
    state.tab = state.tab || 'conversation';
    state.expandedHist = null;
    render();
    focusSelectedCard();
    return;
  }

  if(isSelect){
    if(isLeft || isRight){
      e.preventDefault();
      cycleSelect(active, isRight ? 1 : -1);
    }
    return;
  }

  if(isUp || isDown){
    e.preventDefault();
    moveQueueSelection(isDown ? 1 : -1);
    return;
  }

  if(isLeft || isRight){
    e.preventDefault();
    const delta = isRight ? 1 : -1;
    if(active?.closest('#chanTabs')){ cycleChannel(delta); return; }
    if(active?.closest('#statusTabs')){ cycleStatus(delta); return; }
    if(active?.closest('.filterbar')){ moveFilterFocus(delta); return; }
    cycleDetailTab(delta);
    return;
  }

  if((e.key === 'r' || e.key === 'R') && state.selectedId){ state.statusMap[state.selectedId] = 'resolved'; render(); }
  if((e.key === 'i' || e.key === 'I') && state.selectedId){ state.statusMap[state.selectedId] = 'ignored'; render(); }
  if((e.key === 'u' || e.key === 'U') && state.selectedId){ delete state.statusMap[state.selectedId]; render(); }
};

globalThis.document.addEventListener('keydown', queueKeydownHandler);
globalThis.__ottoQueueKeydownCleanup = () => globalThis.document.removeEventListener('keydown', queueKeydownHandler);

function moveQueueSelection(delta){
  const items = applyFilters();
  if(!items.length) return;
  const idx = items.findIndex(x => x.id === state.selectedId);
  let next = idx === -1 ? 0 : idx + delta;
  next = Math.max(0, Math.min(items.length - 1, next));
  state.selectedId = items[next].id;
  state.tab = state.tab || 'conversation';
  state.expandedHist = null;
  render();
  focusSelectedCard();
}

function focusSelectedCard(){
  setTimeout(() => {
    const card = root.querySelector('.card[data-id="' + state.selectedId + '"]');
    if(card){
      card.focus({preventScroll:true});
      card.scrollIntoView({block:'nearest'});
    }
  }, 0);
}

function cycleChannel(delta){
  const values = Array.from(root.querySelectorAll('#chanTabs .fb-tab')).map(btn => btn.dataset.ch).filter(Boolean);
  if(!values.length) return;
  const idx = Math.max(0, values.indexOf(state.channel));
  const next = values[(idx + delta + values.length) % values.length];
  state.channel = next;
  render();
  focusSelector('#chanTabs .fb-tab[data-ch="' + next + '"]');
}

function cycleStatus(delta){
  const values = Array.from(root.querySelectorAll('#statusTabs .fb-tab')).map(btn => btn.dataset.st).filter(Boolean);
  if(!values.length) return;
  const idx = Math.max(0, values.indexOf(state.status));
  const next = values[(idx + delta + values.length) % values.length];
  state.status = next;
  render();
  focusSelector('#statusTabs .fb-tab[data-st="' + next + '"]');
}

function cycleDetailTab(delta){
  if(!state.selectedId) return;
  const tabs = Array.from(root.querySelectorAll('.tabs .tab')).map(tab => tab.dataset.tab).filter(Boolean);
  if(!tabs.length) return;
  const idx = Math.max(0, tabs.indexOf(state.tab));
  const next = tabs[(idx + delta + tabs.length) % tabs.length];
  state.tab = next;
  state.expandedHist = null;
  renderDetail();
  focusSelector('.tabs .tab[data-tab="' + next + '"]');
}

function cycleSelect(select, delta){
  const options = Array.from(select.options || []);
  if(!options.length) return;
  const next = (select.selectedIndex + delta + options.length) % options.length;
  select.selectedIndex = next;
  select.dispatchEvent(new globalThis.Event('change', {bubbles:true}));
  focusSelector('#' + select.id);
}

function moveFilterFocus(delta){
  const controls = Array.from(root.querySelectorAll('#chanTabs .fb-tab, #statusTabs .fb-tab, #deptSel, #urgentBtn, #mineBtn, #sortSel'));
  if(!controls.length) return;
  const active = globalThis.document.activeElement;
  const idx = controls.indexOf(active);
  const next = controls[(Math.max(0, idx) + delta + controls.length) % controls.length];
  next.focus();
}

function focusSelector(selector){
  setTimeout(() => root.querySelector(selector)?.focus(), 0);
}

function focusSearch(){
  const input = root.querySelector('#searchIn');
  if(!input) return;
  input.focus();
  input.select();
}`,
      )
  }, [items])

  useEffect(() => {
    const root = ref.current
    if (!root || !hydratedScript) return
    const scoped = new Function(
      'root',
      `const document = {
        querySelector: (s) => root.querySelector(s),
        querySelectorAll: (s) => root.querySelectorAll(s),
        addEventListener: (...args) => root.addEventListener(...args),
        removeEventListener: (...args) => root.removeEventListener(...args),
        getElementById: (id) => root.querySelector('#' + id),
      };
      ${hydratedScript}`,
    )
    try {
      scoped(root)
    } catch (e) {
      console.warn('Employee dashboard script error:', e)
    }
    return () => {
      const dashboardWindow = window as Window & { __ottoQueueKeydownCleanup?: () => void }
      dashboardWindow.__ottoQueueKeydownCleanup?.()
    }
  }, [hydratedScript])

  if (permsLoading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-slate-500">
        <span className="mr-2 inline-block h-3 w-3 animate-spin rounded-full border-2 border-slate-300 border-t-brand-500" />
        Loading…
      </div>
    )
  }
  if (!allowed) {
    return <Navigate to="/profile" replace />
  }
  if (!items) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-slate-500">
        <span className="mr-2 inline-block h-3 w-3 animate-spin rounded-full border-2 border-slate-300 border-t-brand-500" />
        Loading queue…
      </div>
    )
  }

  if (error) {
    return (
      <div className="m-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
        Queue failed to load: {error}
      </div>
    )
  }

  return (
    <div
      key={items.map((item) => item.queueItemId).join(':')}
      ref={ref}
      className="employee-dashboard"
      dangerouslySetInnerHTML={{ __html: bodyMarkup }}
    />
  )
}

function toDashboardItem(item: QueueDetail, index: number): DashboardItem {
  const openedAt = new Date(item.openedAt)
  const vehicle = item.vehicle
  const plate = vehicle?.plate || '—'
  const transcript = item.call?.transcript?.length
    ? item.call.transcript
    : transcriptFromText(item.call?.transcriptText)

  return {
    id: index + 1,
    queueItemId: item.id,
    channel: 'call',
    reason: item.reason || 'Inbound call',
    urgent: item.urgent,
    customer: item.customer.displayName,
    phone: item.customer.phone || '—',
    vehicle: {
      plate,
      make: vehicle?.make || (plate === '—' ? 'Prospect' : 'Vehicle'),
      model: vehicle?.model || (plate === '—' ? '— (no vehicle)' : '—'),
      year: vehicle?.year || '',
      vin: vehicle?.vin || '—',
      mileage: '—',
      ownerSince: '',
      warranty: 'none',
    },
    sentiment: normalizeSentiment(item.sentiment),
    dept: item.department || 'Service',
    assignee: null,
    time: timeLabel(openedAt),
    dateLabel: dateLabel(openedAt),
    sortKey: sortKey(openedAt),
    summary: item.summary || 'Queue item awaiting staff review.',
    signals: item.signals || [],
    aiBullets: item.aiBullets?.length
      ? item.aiBullets
      : [item.summary || 'Queue item awaiting staff review.'],
    audioUrl: item.call?.recordingUrlExternal || '',
    transcript,
    history: historyRows(item),
    serviceHistory: serviceRows(item),
  }
}

function transcriptFromText(text?: string | null): QueueTranscriptTurn[] {
  if (!text) return []
  return text
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [speaker, ...body] = line.split(':')
      return {
        t: '',
        spk: speaker?.toLowerCase().includes('ai') ? 'ai' : 'customer',
        text: body.length ? body.join(':').trim() : line,
      } satisfies QueueTranscriptTurn
    })
}

function historyRows(item: QueueDetail): DashboardItem['history'] {
  if (!item.history?.length) {
    return [
      {
        date: dateLabel(new Date(item.openedAt)),
        channel: 'call',
        title: item.reason || 'Current call',
        snip: item.summary || 'Current queue item.',
        outcome: historyOutcome(item.status),
        current: true,
      },
    ]
  }
  return item.history.map((entry) => ({
    date: entry.occurredAt ? dateLabel(new Date(entry.occurredAt)) : '—',
    channel: 'call',
    title: entry.title,
    snip: entry.summary || entry.status || 'Call captured.',
    outcome: entry.current ? historyOutcome(item.status) : 'resolved',
    current: entry.current,
  }))
}

function serviceRows(item: QueueDetail): DashboardItem['serviceHistory'] {
  return [
    {
      date: item.openedAt.slice(0, 10),
      title: item.reason || 'Queue item',
      tag: item.status,
      tagType: item.urgent ? 'risk' : 'warn',
      meta: item.recommendedAction || item.summary || 'Awaiting staff review.',
      current: true,
    },
  ]
}

function normalizeSentiment(value?: string | null): 'pos' | 'neu' | 'neg' {
  if (value === 'pos' || value === 'positive') return 'pos'
  if (value === 'neg' || value === 'negative') return 'neg'
  return 'neu'
}

function historyOutcome(status: QueueStatus): 'pending' | 'resolved' | 'unresolved' {
  if (status === 'open') return 'pending'
  if (status === 'resolved') return 'resolved'
  return 'unresolved'
}

function timeLabel(date: Date): string {
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

function dateLabel(date: Date): string {
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function sortKey(date: Date): number {
  if (Number.isNaN(date.getTime())) return 0
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  const hours = String(date.getHours()).padStart(2, '0')
  const minutes = String(date.getMinutes()).padStart(2, '0')
  return Number(`${year}${month}${day}${hours}${minutes}`)
}
