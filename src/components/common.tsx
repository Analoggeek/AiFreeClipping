import { useEffect, useRef, useState, type ReactNode } from 'react';
import { CheckCircle2, CircleAlert, LoaderCircle, Pause, Play, X } from 'lucide-react';
import { api, pollJob } from '../api';
import type { Job } from '../types';
import { formatYouTubeDownloadError, savedYouTubeCookieBrowser } from '../lib/youtubeCookies';

export function Panel({ title, subtitle, children, action }: { title: string; subtitle?: string; children: ReactNode; action?: ReactNode }) {
  return (
    <section className="panel">
      <header className="panel-head">
        <div>
          <h2>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {action}
      </header>
      {children}
    </section>
  );
}

export function Pill({ children, tone = 'violet' }: { children: ReactNode; tone?: 'violet' | 'green' | 'amber' | 'muted' }) {
  return <span className={`pill pill-${tone}`}>{children}</span>;
}

export function Progress({ value }: { value: number }) {
  return <div className="progress"><div style={{ width: `${Math.max(0, Math.min(100, value))}%` }} /></div>;
}

export function Toast({ message, onClose }: { message: string; onClose: () => void }) {
  useEffect(() => {
    const timer = window.setTimeout(onClose, 6000);
    return () => window.clearTimeout(timer);
  }, [message, onClose]);
  return (
    <div className="toast">
      <CircleAlert size={18} />
      <span>{message}</span>
      <button onClick={onClose} className="icon-btn"><X size={16} /></button>
    </div>
  );
}

export function JobTracker({ jobId, label, onDone, onResume, formatMessage }: {
  jobId: string | null;
  label: string;
  onDone?: (job: Job) => void;
  onResume?: (jobId: string) => void;
  formatMessage?: (message: string) => string;
}) {
  const [activeJobId, setActiveJobId] = useState(jobId);
  const [job, setJob] = useState<Job | null>(null);
  const [controlError, setControlError] = useState('');
  useEffect(() => { setActiveJobId(jobId); }, [jobId]);
  useEffect(() => {
    if (!activeJobId) return;
    setJob(null);
    let seen = '';
    return pollJob(activeJobId, (next) => {
      setJob(next);
      if (next.status !== seen && ['done', 'error', 'cancelled'].includes(next.status)) {
        seen = next.status;
        onDone?.(next);
      }
    });
  }, [activeJobId]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!activeJobId) return null;
  const resumable = ['clip', 'batch', 'export'].includes(job?.kind || '');
  const resume = async () => {
    if (!job) return;
    try {
      const result = await api.resumeJob(job.id);
      setControlError(''); setActiveJobId(result.job_id); onResume?.(result.job_id);
    } catch (error) { setControlError(String(error)); }
  };
  const pause = async () => {
    if (!job) return;
    try { await api.pauseJob(job.id); setControlError(''); }
    catch (error) { setControlError(String(error)); }
  };
  const cancel = async () => {
    if (!job) return;
    try { await api.cancelJob(job.id); setControlError(''); }
    catch (error) { setControlError(String(error)); }
  };
  const icon = job?.status === 'done' ? <CheckCircle2 size={16} /> : job?.status === 'error' ? <CircleAlert size={16} /> : job?.status === 'cancelled' ? <X size={16} /> : job?.status === 'paused' ? <Pause size={16} /> : <LoaderCircle size={16} className="spin" />;
  const message = controlError || job?.message || 'Starting…';
  const displayMessage = formatMessage && !controlError ? formatMessage(message) : message;
  return (
    <div className={`job-tracker job-${job?.status || 'queued'}`}>
      <div className="job-tracker-head">{icon}<strong>{label}</strong><span title={displayMessage}>{displayMessage}</span>
        {resumable && ['running', 'queued'].includes(job?.status || '') && <button className="job-control" onClick={() => void pause()} title="Pause and keep checkpoints"><Pause size={13} /> Pause</button>}
        {resumable && ['paused', 'cancelled'].includes(job?.status || '') && <button className="job-control resume" onClick={() => void resume()} title="Resume from saved checkpoints"><Play size={13} /> Resume</button>}
        {resumable && ['running', 'queued'].includes(job?.status || '') && <button className="job-control" onClick={() => void cancel()} title="Cancel and keep checkpoints"><X size={13} /> Stop</button>}
      </div>
      <Progress value={job?.progress || 0} />
    </div>
  );
}

export function useJobs() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const refresh = async () => {
    try { setJobs((await api.jobs()).jobs || []); } catch { /* offline */ }
  };
  useEffect(() => {
    void refresh();
    const timer = window.setInterval(refresh, 2500);
    return () => window.clearInterval(timer);
  }, []);
  return { jobs, refresh };
}

export function JobProgressList({ jobs }: { jobs: Job[] }) {
  const [dismissed, setDismissed] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem('aifreeclip.dismissedJobs') || '[]') as string[]; }
    catch { return []; }
  });
  const completedAt = useRef<Record<string, number>>({});
  const saveDismissed = (ids: string[]) => {
    setDismissed((current) => {
      const next = [...new Set([...current, ...ids])];
      try { localStorage.setItem('aifreeclip.dismissedJobs', JSON.stringify(next)); } catch { /* private browsing */ }
      return next;
    });
  };
  useEffect(() => {
    const terminal = jobs.filter((job) => ['done', 'error', 'cancelled'].includes(job.status) && !dismissed.includes(job.id));
    if (!terminal.length) return;
    const now = Date.now();
    for (const job of terminal) {
      if (!completedAt.current[job.id]) {
        const updated = Date.parse(job.updated_at || job.created_at || '');
        completedAt.current[job.id] = Number.isFinite(updated) ? Math.min(now, updated) : now;
      }
    }
    const timer = window.setInterval(() => {
      const expired = terminal
        .filter((job) => now - completedAt.current[job.id] >= 0 && Date.now() - completedAt.current[job.id] >= 5000)
        .map((job) => job.id);
      if (expired.length) saveDismissed(expired);
    }, 750);
    return () => window.clearInterval(timer);
  }, [jobs, dismissed]);

  const visible = [...jobs]
    .filter((job) => !dismissed.includes(job.id))
    .sort((a, b) => String(b.updated_at || b.created_at || '').localeCompare(String(a.updated_at || a.created_at || '')));
  const active = visible.filter((job) => job.status === 'running' || job.status === 'queued').length;
  if (!visible.length) return null;

  const closeJob = (job: Job) => {
    if (job.status === 'running' || job.status === 'queued') void api.cancelJob(job.id).catch(() => undefined);
    saveDismissed([job.id]);
  };
  const clearFinished = () => saveDismissed(visible.filter((job) => ['done', 'error', 'cancelled'].includes(job.status)).map((job) => job.id));

  return (
    <div className="sidebar-jobs" aria-label="Background operations">
      <div className="sidebar-jobs-head">
        <span className="nav-label">Operations · {active} active · {visible.length} total</span>
        {visible.some((job) => ['done', 'error', 'cancelled'].includes(job.status)) && <button className="sidebar-jobs-clear" onClick={clearFinished}>Clear done</button>}
      </div>
      <div className="sidebar-job-list">
        {visible.map((job) => {
          const rawMessage = job.message || 'Starting…';
          const message = job.kind === 'download'
            ? formatYouTubeDownloadError(rawMessage, savedYouTubeCookieBrowser())
            : rawMessage;
          return (
            <div className={`sidebar-job job-${job.status}`} key={job.id}>
              <div className="sidebar-job-copy"><strong>{job.kind || 'Working'}</strong><small title={message}>{message}</small></div>
              <span>{job.status === 'done' ? 'Done' : job.status === 'error' ? 'Failed' : job.status === 'cancelled' ? 'Stopped' : job.status === 'paused' ? 'Paused' : `${Math.round(job.progress || 0)}%`}</span>
              {['clip', 'batch', 'export'].includes(job.kind) && ['running', 'queued'].includes(job.status) && <button className="sidebar-job-resume" aria-label={`Pause ${job.kind}`} title="Pause and keep checkpoints" onClick={() => void api.pauseJob(job.id).catch(() => undefined)}><Pause size={12} /></button>}
              {['clip', 'batch', 'export'].includes(job.kind) && ['paused', 'cancelled'].includes(job.status) && <button className="sidebar-job-resume" aria-label={`Resume ${job.kind}`} title="Resume from saved checkpoints" onClick={() => void api.resumeJob(job.id).catch(() => undefined)}><Play size={12} /></button>}
              <button className="sidebar-job-close" aria-label={`${job.status === 'running' || job.status === 'queued' ? 'Cancel' : 'Close'} ${job.kind || 'operation'}`} title={job.status === 'running' || job.status === 'queued' ? 'Cancel and close operation' : 'Close operation'} onClick={() => closeJob(job)}><X size={12} /></button>
              <Progress value={job.status === 'done' ? 100 : job.progress || 0} />
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function formatClock(seconds?: number): string {
  const value = Math.max(0, seconds || 0);
  const mins = Math.floor(value / 60);
  const secs = Math.floor(value % 60);
  return `${mins}:${String(secs).padStart(2, '0')}`;
}

export function EmptyState({ icon, title, detail }: { icon: ReactNode; title: string; detail: string }) {
  return <div className="empty"><div className="empty-icon">{icon}</div><h3>{title}</h3><p>{detail}</p></div>;
}
