import { useEffect, useMemo, useRef, useState } from 'react'
import './employee-dashboard.css'
import bodyHtml from './employee-dashboard.body'
import scriptSource from './employee-dashboard.script'
import { useApi } from '../hooks/useApi'

const orgSlug = import.meta.env.VITE_ORG_SLUG ?? 'default'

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
  const [items, setItems] = useState<DashboardItem[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false

    async function loadQueue() {
      try {
        setError(null)
        const queueItems = await request<QueueItem[]>(`/orgs/${orgSlug}/queue`)
        const details = await Promise.all(
          queueItems.map((item) => request<QueueDetail>(`/orgs/${orgSlug}/queue/${item.id}`)),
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
  }, [request])

  const hydratedScript = useMemo(() => {
    if (!items) return null
    return scriptSource
      .replace(
        /const data = \[[\s\S]*?\];\n\n\/\/ ==================== STATE/,
        `const data = ${JSON.stringify(items)};\n\n// ==================== STATE`,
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
    });
    btn._audio.addEventListener('ended', () => {
      setPlayButtonState(btn, false);
      if(fill) fill.style.width = '100%';
    });
    btn._audio.addEventListener('loadedmetadata', () => {
      if(time) time.textContent = '0:00 / ' + formatAudioTime(btn._audio.duration || 0);
    });
  }
  if(btn._audio.paused){
    document.querySelectorAll('.play-btn').forEach(other => {
      if(other !== btn && other._audio){ other._audio.pause(); setPlayButtonState(other, false); }
    });
    btn._audio.play().then(() => { setPlayButtonState(btn, true); }).catch(() => { setPlayButtonState(btn, false); });
  } else {
    btn._audio.pause();
    setPlayButtonState(btn, false);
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
  }, [hydratedScript])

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
      dangerouslySetInnerHTML={{ __html: bodyHtml }}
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
