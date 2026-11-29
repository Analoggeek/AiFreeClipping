import { useCallback, useEffect, useState } from 'react';
import { Check, Download, ExternalLink, FileVideo, FolderPlus, Link2, LoaderCircle, Scissors, Trash2 } from 'lucide-react';
import { api, mediaUrl, pollJob } from '../api';
import { EmptyState, formatClock, JobTracker, Panel, Pill } from '../components/common';
import type { Media } from '../types';
import type { PageProps } from '../App';
import {
  formatYouTubeDownloadError,
  saveYouTubeCookieBrowser,
  savedYouTubeCookieBrowser,
  YOUTUBE_COOKIE_BROWSERS,
  type YouTubeCookieBrowser,
} from '../lib/youtubeCookies';

export default function Downloads({ notify, openClipper }: PageProps) {
  const [mode, setMode] = useState<'auto' | 'single' | 'playlist'>('auto');
  const [quality, setQuality] = useState('max');
  const [url, setUrl] = useState('');
  const [folder, setFolder] = useState('');
  const [cookiesFromBrowser, setCookiesFromBrowser] = useState<YouTubeCookieBrowser>(savedYouTubeCookieBrowser);
  const [jobBrowser, setJobBrowser] = useState<YouTubeCookieBrowser>('');
  const [info, setInfo] = useState<Record<string, unknown> | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [media, setMedia] = useState<Media[]>([]);

  const refresh = useCallback(() => {
    api.media().then((result) => setMedia(result.media)).catch(() => undefined);
  }, []);
  useEffect(refresh, [refresh]);
  useEffect(() => {
    api.folders().then((result) => {
      if (result.folders?.downloads) setFolder(result.folders.downloads);
    }).catch(() => undefined);
  }, []);

  const inspect = async () => {
    if (!url.trim()) return;
    setBusy(true);
    try {
      const result = await api.inspect(url.trim(), mode, cookiesFromBrowser);
      setInfo(result.info);
    } catch (error) {
      notify(formatYouTubeDownloadError(String(error), cookiesFromBrowser));
    } finally { setBusy(false); }
  };

  const start = async () => {
    if (!url.trim()) { notify('Paste a video or playlist URL first.'); return; }
    setBusy(true);
    try {
      const result = await api.download({
        url: url.trim(), mode, quality, folder: folder || undefined,
        cookies_from_browser: cookiesFromBrowser || undefined,
      });
      setJobBrowser(cookiesFromBrowser);
      setJobId(result.job_id);
      notify('Download started. You can keep working while it runs.');
    } catch (error) { notify(formatYouTubeDownloadError(String(error), cookiesFromBrowser)); } finally { setBusy(false); }
  };

  const pickFolder = async () => {
    if (!window.desktop) { notify('Folder picker is available in the desktop app.'); return; }
    const selected = await window.desktop.selectDirectory();
    if (selected) {
      setFolder(selected);
      try { await api.setFolder('downloads', selected); notify('Download folder saved.'); } catch { /* keep working */ }
    }
  };

  useEffect(() => {
    if (!jobId) return;
    return pollJob(jobId, (job) => {
      if (job.status === 'done') { refresh(); setInfo(null); }
      if (job.status === 'error') notify(formatYouTubeDownloadError(job.error || job.message, jobBrowser));
      if (job.status === 'cancelled') notify('Download cancelled.');
    });
  }, [jobId, jobBrowser, notify, refresh]);

  const removeVideo = async (item: Media) => {
    const detail = item.source_url
      ? 'This removes the video from the library and deletes its downloaded source file unless another library item, rendered clip, or saved project still uses it.'
      : 'This removes the video from the library. The original imported file will stay on disk.';
    if (!window.confirm(`Remove “${item.title}”?\n\n${detail}`)) return;
    try {
      const result = await api.deleteMedia(item.id, true);
      await refresh();
      notify(result.file_error
        ? `Removed from library, but could not delete the source file: ${result.file_error}`
        : result.file_deleted ? 'Video and downloaded source file deleted.'
          : result.file_kept_shared ? 'Video removed from the library; its source file was kept because another library item, rendered clip, or saved project uses it.'
            : 'Video removed from the library.');
    } catch (error) { notify(String(error)); }
  };

  return (
    <div className="stack">
      <Panel title="Download from any link" subtitle="YouTube, Instagram, TikTok, Twitch and 1000+ sites via yt-dlp — max quality with audio merged">
        <div className="form-grid">
          <label className="field wide">
            <span>Video or playlist URL</span>
            <div className="input-row">
              <Link2 size={17} />
              <input value={url} onChange={(event) => setUrl(event.target.value)} placeholder="https://youtube.com/watch?v=… or playlist URL" />
              <button className="ghost-btn" disabled={busy} onClick={inspect}>{busy ? <LoaderCircle size={15} className="spin" /> : <Check size={15} />} Inspect</button>
            </div>
          </label>
          <label className="field"><span>Mode</span>
            <select value={mode} onChange={(event) => setMode(event.target.value as typeof mode)}>
              <option value="auto">Auto detect</option><option value="single">Single video</option><option value="playlist">Full playlist</option>
            </select>
          </label>
          <label className="field"><span>Quality</span>
            <select value={quality} onChange={(event) => setQuality(event.target.value)}>
              <option value="max">Maximum available (4K/8K if offered)</option>
              <option value="1080p">Up to 1080p</option><option value="720p">Up to 720p</option><option value="audio">Audio only</option>
            </select>
          </label>
          <label className="field wide"><span>YouTube sign-in (optional)</span>
            <select value={cookiesFromBrowser} onChange={(event) => {
              const browser = event.target.value as YouTubeCookieBrowser;
              setCookiesFromBrowser(browser);
              saveYouTubeCookieBrowser(browser);
            }}>
              {YOUTUBE_COOKIE_BROWSERS.map((browser) => <option key={browser.value} value={browser.value}>{browser.label}</option>)}
            </select>
            <small className="hint">Choose a browser where you are signed in to YouTube. Your browser choice is remembered; yt-dlp reads matching cookies locally for the request, and the app does not store cookie contents. YouTube may still challenge the session.</small>
          </label>
          <label className="field wide"><span>Save folder</span>
            <div className="input-row">
              <input value={folder} onChange={(event) => setFolder(event.target.value)} placeholder="Default: ~/.AiFreeClipping/downloads" />
              <button className="ghost-btn" onClick={pickFolder}><FolderPlus size={15} /> Browse</button>
            </div>
          </label>
        </div>
        {info && (
          <div className="info-card">
            <strong>{String(info.title || 'Resolved media')}</strong>
            <div>{Object.entries(info || {}).filter(([, value]) => typeof value !== 'object').slice(0, 6).map(([key, value]) => <Pill key={key}>{key}: {String(value)}</Pill>)}</div>
          </div>
        )}
        <div className="panel-actions">
          <button className="primary" disabled={busy} onClick={start}><Download size={17} /> Download {mode === 'playlist' ? 'playlist' : 'video'}</button>
          {jobId && <JobTracker
            jobId={jobId}
            label="Download"
            formatMessage={(message) => formatYouTubeDownloadError(message, jobBrowser)}
            onDone={(job) => { if (job.status === 'done') notify('Saved to your local library.'); }}
          />}
        </div>
      </Panel>

      <Panel title={`Video library · ${media.length}`} subtitle="Click a video to send it to the AI Clipper" action={<button className="ghost-btn" onClick={refresh}>Refresh</button>}>
        {media.length === 0 ? (
          <EmptyState icon={<FileVideo size={30} />} title="No videos yet" detail="Download a link above or import a local file to build your library." />
        ) : (
          <div className="media-grid">
            {media.map((item) => (
              <article className="media-card" key={item.id} onClick={() => openClipper([item.id])}>
                <div className="thumb">
                  {item.thumbnail ? <img src={mediaUrl(item.thumbnail)} alt="" /> : <FileVideo size={28} />}
                  <span>{formatClock(item.duration)}</span>
                </div>
                <div className="media-info"><strong title={item.title}>{item.title}</strong><small>{item.width}×{item.height}{item.playlist_id ? ' · playlist' : ''}</small></div>
                <div className="media-actions">
                  <button className="chip-btn" onClick={(event) => { event.stopPropagation(); openClipper([item.id]); }}><Scissors size={14} /> Clip</button>
                  <button className="icon-btn" title="Open file" onClick={(event) => { event.stopPropagation(); window.desktop?.openPath(item.path); }}><ExternalLink size={15} /></button>
                  <button className="icon-btn danger" title="Remove video" aria-label={`Remove ${item.title}`} onClick={(event) => { event.stopPropagation(); void removeVideo(item); }}><Trash2 size={15} /></button>
                </div>
              </article>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
