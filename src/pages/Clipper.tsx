import { useCallback, useEffect, useRef, useState, type Dispatch, type SetStateAction } from 'react';
import {
  ArrowLeft, ArrowRight, BoxSelect, Check, CircleAlert, Clapperboard, Copy, Cpu, Download, Film, ImagePlus,
  LoaderCircle, WandSparkles, Pause, Play, Plus, Scissors, Volume2,
} from 'lucide-react';
import { api, mediaUrl, pollJob } from '../api';
import { EmptyState, formatClock, JobTracker, Panel, Pill } from '../components/common';
import type { Candidate, Media } from '../types';
import { drawVideoComposition, type CropOutlineStyle } from '../lib/composition';
import type { PageProps } from '../App';

type Box = { x: number; y: number; w: number; h: number };
type RegionItem = { id: string; label: string; box: Box; color: string };
type RegionLayout = { preset: string; boxes: RegionItem[]; splitRatio: number; outlineStyle: CropOutlineStyle };
type Props = PageProps & {
  mediaSelection: string[];
  setMediaSelection: Dispatch<SetStateAction<string[]>>;
};

const STEPS = ['Select videos', 'Mark region', 'Viral settings', 'AI results'];

const FULL: Box = { x: 0, y: 0, w: 1, h: 1 };
const REGION_PRESETS: Array<{ id: string; label: string; icon: string; splitRatio?: number; boxes: Array<{ id: string; label: string; box: Box }> }> = [
  { id: 'full', label: 'Full frame', icon: '▣', boxes: [] },
  {
    id: 'top-game-bottom-player', label: 'Gameplay top · player bottom', icon: '▤▣', splitRatio: 0.58,
    boxes: [
      { id: 'gameplay', label: 'Gameplay', box: { x: 0, y: 0, w: 1, h: 0.58 } },
      { id: 'player', label: 'Player', box: { x: 0, y: 0.58, w: 1, h: 0.42 } },
    ],
  },
  {
    id: 'top-player-bottom-game', label: 'Player top · gameplay bottom', icon: '◉▤', splitRatio: 0.42,
    boxes: [
      { id: 'player', label: 'Player', box: { x: 0, y: 0, w: 1, h: 0.42 } },
      { id: 'gameplay', label: 'Gameplay', box: { x: 0, y: 0.42, w: 1, h: 0.58 } },
    ],
  },
  {
    id: 'square-player-full-game', label: 'Square player · full gameplay', icon: '◱',
    boxes: [
      { id: 'gameplay', label: 'Gameplay', box: FULL },
      { id: 'player', label: 'Player (square)', box: { x: 0.03, y: 0.03, w: 0.34, h: 0.34 } },
    ],
  },
  {
    id: 'side-by-side', label: 'Player side · gameplay side', icon: '◫', splitRatio: 0.62,
    boxes: [
      { id: 'gameplay', label: 'Gameplay', box: { x: 0, y: 0, w: 0.62, h: 1 } },
      { id: 'player', label: 'Player', box: { x: 0.62, y: 0, w: 0.38, h: 1 } },
    ],
  },
];

const COLORS = ['#22d3ee', '#a78bfa', '#34d399', '#fbbf24'];
const DEFAULT_REGION_LAYOUT: RegionLayout = { preset: 'full', boxes: [], splitRatio: 0.58, outlineStyle: 'clean' };

export default function Clipper({ notify, openEditor, openExport, mediaSelection, setMediaSelection }: Props) {
  const [media, setMedia] = useState<Media[]>([]);
  const [step, setStep] = useState(0);
  const [regions, setRegions] = useState<Record<string, RegionLayout>>({});
  const [activeRegionId, setActiveRegionId] = useState('gameplay');
  const [settings, setSettings] = useState({
    count: 5, min_duration: 15, max_duration: 60, platform: 'shorts', style: 'hype',
    sound_effects: true, stickers: true, use_llm: true, music: '', resolution: 'source' as 'source' | '1080p' | '720p',
  });
  const [jobId, setJobId] = useState<string | null>(null);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [discoveryWarnings, setDiscoveryWarnings] = useState<string[]>([]);
  const [checked, setChecked] = useState<string[]>([]);
  const [renderJobs, setRenderJobs] = useState<Record<string, string>>({});
  const [batchJob, setBatchJob] = useState<string | null>(null);
  const [batchPending, setBatchPending] = useState(false);
  const [hardwareByClip, setHardwareByClip] = useState<Record<string, Record<string, unknown>>>({});
  const [busy, setBusy] = useState(false);
  const [previewTime, setPreviewTime] = useState(0);
  const [previewPlaying, setPreviewPlaying] = useState(false);
  const regionVideoRef = useRef<HTMLVideoElement>(null);
  const cropCanvasRef = useRef<HTMLCanvasElement>(null);

  const refresh = useCallback(() => {
    api.media().then((result) => {
      setMedia(result.media);
      const available = new Set(result.media.map((item) => item.id));
      setMediaSelection((current) => current.filter((id) => available.has(id)));
    }).catch(() => undefined);
    api.clips().then((result) => setCandidates(result.clips)).catch(() => undefined);
  }, [setMediaSelection]);
  useEffect(refresh, [refresh]);

  const refreshRenderedCandidates = useCallback(async () => {
    try {
      const result = await api.clips();
      const byId = new Map<string, Candidate>();
      for (const clip of result.clips) if (clip.id) byId.set(clip.id, clip);
      setCandidates((current) => current.map((clip) => {
        const updated = clip.id ? byId.get(clip.id) : undefined;
        return updated ? { ...clip, ...updated } : clip;
      }));
    } catch {
      // The render job remains visible; keep the discovered moments if refresh fails.
    }
  }, []);

  const selectedMedia = media.filter((item) => mediaSelection.includes(item.id));
  const preview = selectedMedia[0];
  const layout: RegionLayout = preview ? regions[preview.id] || DEFAULT_REGION_LAYOUT : DEFAULT_REGION_LAYOUT;
  const activeRegion = layout.boxes.find((item) => item.id === activeRegionId) || layout.boxes[0] || null;
  const hasSplitRatio = ['top-game-bottom-player', 'top-player-bottom-game', 'side-by-side'].includes(layout.preset) && layout.boxes.length >= 2;
  const firstPanelLabel = layout.boxes[0]?.label || 'First area';
  const secondPanelLabel = layout.boxes[1]?.label || 'Second area';

  const applyPreset = (preset: typeof REGION_PRESETS[number]) => {
    if (!preview) return;
    const boxes = preset.boxes.map((item, index) => ({ ...item, color: COLORS[index % COLORS.length] }));
    setRegions((current) => {
      const previous = current[preview.id] || DEFAULT_REGION_LAYOUT;
      return {
        ...current,
        [preview.id]: {
          preset: preset.id,
          boxes,
          splitRatio: preset.splitRatio ?? previous.splitRatio,
          outlineStyle: previous.outlineStyle || 'clean',
        },
      };
    });
    if (boxes[0]) setActiveRegionId(boxes[0].id);
  };

  const updateSplitRatio = (splitRatio: number) => {
    if (!preview) return;
    setRegions((current) => {
      const existing = current[preview.id] || DEFAULT_REGION_LAYOUT;
      return { ...current, [preview.id]: { ...existing, splitRatio } };
    });
  };

  const updateOutlineStyle = (outlineStyle: CropOutlineStyle) => {
    if (!preview) return;
    setRegions((current) => {
      const existing = current[preview.id] || DEFAULT_REGION_LAYOUT;
      return { ...current, [preview.id]: { ...existing, outlineStyle } };
    });
  };

  const updateBox = (regionId: string, box: Box) => {
    if (!preview) return;
    setRegions((current) => {
      const existing = current[preview.id] || { ...DEFAULT_REGION_LAYOUT, preset: 'custom' };
      const boxes = existing.boxes.some((item) => item.id === regionId)
        ? existing.boxes.map((item) => item.id === regionId ? { ...item, box } : item)
        : [...existing.boxes, { id: regionId, label: regionId, box, color: COLORS[existing.boxes.length % COLORS.length] }];
      // Editing the crop geometry must not discard the chosen composition. The
      // preset defines panel order (player/gameplay); this only updates a crop.
      return { ...current, [preview.id]: { ...existing, boxes } };
    });
  };

  const removeBox = (regionId: string) => {
    if (!preview) return;
    setRegions((current) => {
      const existing = current[preview.id] || DEFAULT_REGION_LAYOUT;
      const boxes = existing.boxes.filter((item) => item.id !== regionId);
      const preset = boxes.length >= 2 && existing.preset !== 'custom'
        ? existing.preset
        : boxes.length ? 'custom' : 'full';
      return { ...current, [preview.id]: { ...existing, preset, boxes } };
    });
  };

  const addCustomRegion = () => {
    if (!preview) return;
    const index = layout.boxes.length + 1;
    const region: RegionItem = {
      id: `custom-${Date.now()}`, label: `Custom focus ${index}`,
      box: { x: 0.2, y: 0.2, w: 0.6, h: 0.6 }, color: COLORS[(index - 1) % COLORS.length],
    };
    setRegions((current) => ({
      ...current,
      [preview.id]: { ...layout, preset: 'custom', boxes: [...layout.boxes, region] },
    }));
    setActiveRegionId(region.id);
  };

  const copyRegionToSelected = () => {
    if (!preview || selectedMedia.length < 2) return;
    setRegions((current) => {
      const selectedLayout = current[preview.id] || DEFAULT_REGION_LAYOUT;
      const next = { ...current };
      for (const item of selectedMedia) {
        if (item.id !== preview.id) {
          next[item.id] = {
            preset: selectedLayout.preset,
            splitRatio: selectedLayout.splitRatio,
            outlineStyle: selectedLayout.outlineStyle,
            boxes: selectedLayout.boxes.map((box) => ({ ...box, box: { ...box.box } })),
          };
        }
      }
      return next;
    });
    notify(`Region layout copied to ${selectedMedia.length - 1} other selected video(s).`);
  };

  const cropAspect = settings.platform === 'landscape' ? '16:9' : '9:16';
  useEffect(() => {
    const video = regionVideoRef.current;
    const canvas = cropCanvasRef.current;
    if (!canvas) return;
    const draw = () => drawVideoComposition(video!, canvas, {
      aspect: cropAspect,
      regions: layout.boxes.map((item) => item.box),
      region: activeRegion?.box || null,
      layout: layout.preset,
      splitRatio: layout.splitRatio,
      outlineStyle: layout.outlineStyle,
    });
    if (!video) {
      drawVideoComposition({} as HTMLVideoElement, canvas, { aspect: cropAspect });
      return;
    }
    let animation = 0;
    const tick = () => {
      draw();
      if (!video.paused && !video.ended) animation = window.requestAnimationFrame(tick);
    };
    const start = () => { draw(); if (!video.paused) animation = window.requestAnimationFrame(tick); };
    video.addEventListener('loadeddata', start);
    video.addEventListener('seeked', draw);
    video.addEventListener('timeupdate', draw);
    video.addEventListener('play', start);
    draw();
    return () => {
      video.removeEventListener('loadeddata', start);
      video.removeEventListener('seeked', draw);
      video.removeEventListener('timeupdate', draw);
      video.removeEventListener('play', start);
      if (animation) window.cancelAnimationFrame(animation);
    };
  }, [preview?.id, layout, activeRegion?.box, cropAspect]);

  const importFiles = async () => {
    if (!window.desktop) { notify('Local file picker works inside the desktop app.'); return; }
    const paths = await window.desktop.selectFiles();
    if (!paths.length) return;
    try {
      const result = await api.importMedia(paths);
      setMedia((current) => [...result.media, ...current]);
      setMediaSelection([...new Set([...mediaSelection, ...result.media.map((item) => item.id)])]);
      notify(`Imported ${result.media.length} local file(s).`);
    } catch (error) { notify(String(error)); }
  };

  const findMoments = async () => {
    const requestedIds = [...new Set(mediaSelection)];
    if (!requestedIds.length) { notify('Select at least one video first.'); return; }
    setDiscoveryWarnings([]);
    setBusy(true);
    let jobStarted = false;
    try {
      // Refresh before starting so selections left behind after a library delete
      // cannot submit an ID that no longer exists in the local database.
      const latest = await api.media();
      setMedia(latest.media);
      const available = new Set(latest.media.map((item) => item.id));
      const validIds = requestedIds.filter((id) => available.has(id));
      const missingCount = requestedIds.length - validIds.length;
      setMediaSelection(validIds);
      if (!validIds.length) {
        notify('The selected video is no longer in your library. Refresh and select a video again.');
        return;
      }
      if (missingCount) {
        notify(`${missingCount} unavailable selection(s) skipped; analyzing ${validIds.length} available video(s).`);
      }
      const proposalSettings: Record<string, unknown> = { ...settings };
      const result = await api.propose({
        media_ids: validIds,
        regions: validIds.map((id) => {
          const selection = regions[id] || DEFAULT_REGION_LAYOUT;
          return {
            media_id: id,
            kind: selection.boxes.length ? 'custom' : 'full',
            box: selection.boxes.find((item) => item.id === activeRegionId)?.box || selection.boxes[0]?.box,
            boxes: selection.boxes.map((item) => item.box),
            layout: selection.preset,
            split_ratio: selection.splitRatio,
            outline_style: selection.outlineStyle,
          };
        }),
        ...proposalSettings,
      });
      setJobId(result.job_id);
      jobStarted = true;
    } catch (error) { notify(String(error)); }
    finally { if (!jobStarted) setBusy(false); }
  };

  useEffect(() => {
    if (!jobId) return;
    return pollJob(jobId, (job) => {
      if (job.status === 'done') {
        const newCandidates = Array.isArray(job.result?.clips)
          ? job.result.clips as Candidate[]
          : [];
        const warnings = Array.isArray(job.result?.warnings)
          ? job.result.warnings.map((warning: unknown) => String(warning))
          : [];
        setCandidates(newCandidates);
        setChecked([]);
        setDiscoveryWarnings(warnings);
        setBusy(false);
        setStep(3);
        notify(warnings.length
          ? `Viral moments are ready. ${warnings[0]}${warnings.length > 1 ? ` (+${warnings.length - 1} more)` : ''}`
          : `${newCandidates.length} viral moment(s) are ready. Render MP4s from this screen to create downloadable clips.`);
      }
      if (job.status === 'error') {
        setBusy(false);
        notify(job.error || job.message);
      }
      if (job.status === 'cancelled') {
        setBusy(false);
        notify('AI analysis stopped. Saved transcript progress will resume on the next run.');
      }
      if (job.status === 'paused') {
        setBusy(false);
        notify('AI analysis paused. Use Resume to continue from the saved transcript checkpoint.');
      }
    });
  }, [jobId, notify]);

  const effectPayload = (clip?: Candidate) => {
    const looks = {
      hype: { speed: 1.04, brightness: 0.02, contrast: 1.05, saturation: 1.08 },
      story: { speed: 1, brightness: 0, contrast: 1.02, saturation: 1 },
      clean: { speed: 1, brightness: 0, contrast: 1, saturation: 1 },
      cinematic: { speed: 1, brightness: 0.01, contrast: 1.08, saturation: 1.04 },
    };
    const look = looks[settings.style as keyof typeof looks] || looks.hype;
    return {
      aspect: settings.platform === 'landscape' ? '16:9' : '9:16',
      resolution: settings.resolution,
      sfx: settings.sound_effects ? ['whoosh', 'pop'] : [],
      music: settings.music.trim() || null, music_volume: 0.18,
      ...look,
      blur_background: true, watermark: true,
      // A candidate keeps the exact region chosen when it was analyzed; never
      // let the currently previewed source silently override that saved crop.
      region: clip ? clip.region || null : null,
      regions: clip ? clip.regions || [] : [],
      region_layout: clip ? clip.region_layout || null : null,
      split_ratio: clip?.split_ratio ?? null,
      outline_style: clip?.outline_style ?? null,
    };
  };

  const copyEffectsToAll = async () => {
    const ids = candidates.map((clip) => clip.id || '').filter(Boolean);
    if (!ids.length) { notify('Generate clips first.'); return; }
    try {
      const effectsByClip = Object.fromEntries(
        candidates.filter((clip) => clip.id && ids.includes(clip.id))
          .map((clip) => [clip.id as string, effectPayload(clip)]),
      );
      const result = await api.applyEffects(ids, {}, effectsByClip);
      notify(`Applied the current export settings to ${result.changed} clip(s).`);
    } catch (error) { notify(String(error)); }
  };

  const saveCandidateText = async (
    clipId: string,
    patch: Partial<Pick<Candidate, 'title'>>,
  ) => {
    if (!clipId) return;
    try {
      const result = await api.patchClip(clipId, patch);
      setCandidates((current) => current.map((item) => item.id === clipId ? { ...item, ...result.clip } : item));
    } catch (error) { notify(`Could not save clip title: ${String(error)}`); }
  };

  const renderOne = async (clip: Candidate) => {
    const clipId = clip.id || '';
    if (!clipId) return;
    try {
      const result = await api.renderClip(clipId, effectPayload(clip));
      setRenderJobs((current) => ({ ...current, [clipId]: result.job_id }));
    } catch (error) { notify(String(error)); }
  };

  const exportAll = async () => {
    const ids = checked.length ? checked : candidates.map((clip) => clip.id || '').filter(Boolean);
    if (!ids.length) { notify('No clips to render yet.'); return; }
    setBatchPending(true);
    try {
      const effectsByClip = Object.fromEntries(
        candidates.filter((clip) => clip.id && ids.includes(clip.id))
          .map((clip) => [clip.id as string, effectPayload(clip)]),
      );
      const result = await api.exportBatch(
        ids,
        settings.platform === 'landscape' ? '16:9' : '9:16',
        settings.resolution,
        effectsByClip,
      );
      setBatchJob(result.job_id);
    } catch (error) {
      setBatchPending(false);
      notify(String(error));
    }
  };

  const renderCount = checked.length || candidates.length;
  const renderedCount = candidates.filter((clip) => Boolean(clip.output)).length;

  return (
    <div className="stack">
      <div className="stepper">
        {STEPS.map((label, index) => (
          <button key={label} className={`step ${index === step ? 'active' : ''} ${index < step ? 'done' : ''}`} onClick={() => setStep(index)}>
            <span>{index < step ? <Check size={14} /> : index + 1}</span>{label}
          </button>
        ))}
      </div>

      {step === 0 && (
        <Panel title="Select source videos" subtitle="Clip one video or combine several — imported local files work too" action={<button className="ghost-btn" onClick={importFiles}><Plus size={15} /> Import local files</button>}>
          {media.length === 0 ? <EmptyState icon={<Film size={30} />} title="Your library is empty" detail="Download videos first, or import a file from your computer." /> : (
            <div className="select-grid">
              {media.map((item) => {
                const active = mediaSelection.includes(item.id);
                return (
                  <button key={item.id} className={`select-card ${active ? 'active' : ''}`} onClick={() => setMediaSelection(active ? mediaSelection.filter((id) => id !== item.id) : [...mediaSelection, item.id])}>
                    <div className="thumb">{item.thumbnail ? <img src={mediaUrl(item.thumbnail)} alt="" /> : <Film size={24} />}<span>{formatClock(item.duration)}</span></div>
                    <strong>{item.title}</strong>
                    <small>{active ? 'Selected' : 'Click to select'}</small>
                  </button>
                );
              })}
            </div>
          )}
          <div className="panel-actions"><button className="primary" disabled={!mediaSelection.length} onClick={() => setStep(1)}>Continue to region <ArrowRight size={16} /></button></div>
        </Panel>
      )}

      {step === 1 && (
        <Panel title="Choose what the AI should watch" subtitle="Mark several areas in the same clip — player, gameplay, HUD or anything else. The AI scores every selected area.">
          <div className="region-layout">
            <div className="region-preview">
              {preview ? (
                <>
                  <div className="video-stage">
                    <video
                      ref={regionVideoRef}
                      src={mediaUrl(`/api/media/${preview.id}/stream`)}
                      playsInline
                      preload="metadata"
                      onTimeUpdate={(event) => setPreviewTime(event.currentTarget.currentTime)}
                      onPlay={() => setPreviewPlaying(true)}
                      onPause={() => setPreviewPlaying(false)}
                      onEnded={() => setPreviewPlaying(false)}
                    />
                    <RegionOverlay
                      boxes={layout.boxes}
                      activeId={activeRegion?.id || ''}
                      sourceAspect={preview.width && preview.height ? preview.width / preview.height : 16 / 9}
                      onChange={(box) => activeRegion && updateBox(activeRegion.id, box)}
                    />
                  </div>
                  <div className="region-transport">
                    <button className="icon-btn" title={previewPlaying ? 'Pause source preview' : 'Play source preview'} onClick={() => {
                      const video = regionVideoRef.current;
                      if (!video) return;
                      if (video.paused) void video.play().catch((error) => notify(String(error)));
                      else video.pause();
                    }}>{previewPlaying ? <Pause size={15} /> : <Play size={15} />}</button>
                    <input
                      aria-label="Source video preview position"
                      type="range" min="0" max={Math.max(0.1, preview.duration || 0.1)} step="0.1"
                      value={Math.min(previewTime, preview.duration || 0)}
                      onChange={(event) => {
                        const value = Number(event.target.value);
                        setPreviewTime(value);
                        if (regionVideoRef.current) regionVideoRef.current.currentTime = value;
                      }}
                    />
                    <span>{previewTime.toFixed(1)}s / {(preview.duration || 0).toFixed(1)}s</span>
                  </div>
                </>
              ) : <EmptyState icon={<BoxSelect size={28} />} title="No video selected" detail="Go back and select a video." />}
            </div>
            <div className="region-side">
              <h3>Layout presets</h3>
              {REGION_PRESETS.map((preset) => (
                <button key={preset.id} className={`preset ${layout.preset === preset.id ? 'active' : ''}`} onClick={() => applyPreset(preset)}>
                  <b>{preset.icon}</b>{preset.label}
                </button>
              ))}
              {hasSplitRatio && (
                <label className="field composition-range">
                  <span>Composition split · {Math.round(layout.splitRatio * 100)}% / {100 - Math.round(layout.splitRatio * 100)}%</span>
                  <input type="range" min="0.25" max="0.75" step="0.01" value={layout.splitRatio} onChange={(event) => updateSplitRatio(Number(event.target.value))} aria-label="Adjust gameplay and player composition proportions" />
                  <small>{firstPanelLabel} {Math.round(layout.splitRatio * 100)}% <i /> {secondPanelLabel} {100 - Math.round(layout.splitRatio * 100)}%</small>
                </label>
              )}
              <label className="field composition-outline">
                <span>Crop outline style</span>
                <select value={layout.outlineStyle} onChange={(event) => updateOutlineStyle(event.target.value as CropOutlineStyle)}>
                  <option value="none">No outline</option><option value="clean">Clean white</option><option value="neon">Cyan neon glow</option><option value="double">Double line</option>
                </select>
              </label>
              <button className="chip-btn add-region" disabled={!preview} onClick={addCustomRegion}><Plus size={14} /> Add custom region</button>
              <h3 className="region-subhead">Areas in this clip</h3>
              {layout.boxes.length === 0 && <p className="hint">Full frame is selected. Add a custom region, choose an area, then drag on the video to crop to it.</p>}
              {layout.boxes.map((item) => (
                <div key={item.id} className={`region-chip ${activeRegion?.id === item.id ? 'active' : ''}`}>
                  <button onClick={() => setActiveRegionId(item.id)}><i style={{ background: item.color }} />{item.label} · {Math.round(item.box.w * 100)}×{Math.round(item.box.h * 100)}%</button>
                  <button className="region-remove" title={`Remove ${item.label}`} onClick={() => removeBox(item.id)}>×</button>
                </div>
              ))}
              <p className="hint">Choose an area above, then drag on the source video to redraw it. The rendered MP4 and the preview at right use the same crop.</p>
              {selectedMedia.length > 1 && (
                <div className="region-copy-row">
                  <Pill tone="amber">{selectedMedia.length} videos selected</Pill>
                  <button className="chip-btn" onClick={copyRegionToSelected}>Use this region for all</button>
                </div>
              )}
              <div className="panel-actions"><button className="ghost-btn" onClick={() => setStep(0)}><ArrowLeft size={15} /> Back</button><button className="primary" onClick={() => setStep(2)}>Next <ArrowRight size={16} /></button></div>
            </div>
            <div className="crop-preview-card">
              <h3>Rendered composition preview</h3>
              <p className="hint">All selected player/gameplay regions appear here in the same order and positions as the exported MP4.</p>
              <div className={`crop-preview-frame ${settings.platform === 'landscape' ? 'landscape' : 'portrait'}`}>
                <canvas ref={cropCanvasRef} aria-label="Live preview of the selected crop" />
              </div>
              <Pill tone={layout.boxes.length ? 'green' : 'muted'}>{layout.boxes.length ? layout.boxes.map((item) => item.label).join(' + ') : 'Full frame'}</Pill>
              <small className="crop-preview-time">Preview frame: {previewTime.toFixed(1)}s</small>
            </div>
          </div>
        </Panel>
      )}

      {step === 2 && (
        <Panel title="Viral clip settings" subtitle="Tune the AI to your channel style — every setting flows into the editor and export">
          <div className="form-grid four">
            <label className="field"><span>Number of clips</span><input type="number" min={1} step={1} value={settings.count} onChange={(event) => setSettings({ ...settings, count: Math.max(1, Math.round(Number(event.target.value) || 1)) })} /><small className="hint">No fixed clip cap; only distinct, evidence-backed moments are returned.</small></label>
            <label className="field"><span>Minimum seconds</span><input type="number" min={5} max={120} value={settings.min_duration} onChange={(event) => setSettings({ ...settings, min_duration: Number(event.target.value) })} /></label>
            <label className="field"><span>Maximum seconds</span><input type="number" min={10} max={180} value={settings.max_duration} onChange={(event) => setSettings({ ...settings, max_duration: Number(event.target.value) })} /></label>
            <label className="field"><span>Platform</span>
              <select value={settings.platform} onChange={(event) => setSettings({ ...settings, platform: event.target.value })}>
                <option value="shorts">Portrait short · 9:16</option><option value="reels">Instagram Reels</option><option value="tiktok">TikTok</option><option value="landscape">Landscape video</option>
              </select>
            </label>
            <label className="field"><span>Editing style</span>
              <select value={settings.style} onChange={(event) => setSettings({ ...settings, style: event.target.value })}>
                <option value="hype">High energy</option><option value="story">Storytelling</option><option value="clean">Clean / minimal</option><option value="cinematic">Cinematic</option>
              </select>
            </label>
            <label className="field"><span>Background music path (optional)</span><input value={settings.music} onChange={(event) => setSettings({ ...settings, music: event.target.value })} placeholder="~/.AiFreeClipping/assets/music/track.mp3" /></label>
            <label className="field"><span>Export quality</span>
              <select value={settings.resolution} onChange={(event) => setSettings({ ...settings, resolution: event.target.value as typeof settings.resolution })}>
                <option value="source">Source quality · recommended</option><option value="1080p">1080p</option><option value="720p">720p</option>
              </select>
            </label>
          </div>
          <div className="toggle-grid">
            {([
              ['sound_effects', 'Sound effects', <Volume2 size={16} />],
              ['stickers', 'AI stickers / images', <ImagePlus size={16} />],
              ['use_llm', 'Gemma title & rerank', <WandSparkles size={16} />],
            ] as const).map(([key, label, icon]) => (
              <label className="toggle" key={key}>
                <input type="checkbox" checked={settings[key]} onChange={(event) => setSettings({ ...settings, [key]: event.target.checked })} />
                <span>{icon}</span>{label}
              </label>
            ))}
          </div>
          <div className="panel-actions">
            <button className="ghost-btn" onClick={() => setStep(1)}><ArrowLeft size={15} /> Back</button>
            <button className="primary" disabled={busy || !mediaSelection.length} onClick={findMoments}>
              {busy ? <LoaderCircle size={16} className="spin" /> : <Scissors size={17} />} Find viral moments
            </button>
          </div>
          {jobId && <JobTracker jobId={jobId} label="AI analysis pipeline" onResume={(nextId) => { setBusy(true); setJobId(nextId); }} />}
        </Panel>
      )}

      {step === 3 && (
        <Panel title="AI-picked clips" subtitle={`${candidates.length} moments found · ${renderedCount} rendered MP4${renderedCount === 1 ? '' : 's'} ready`} action={
          <div className="panel-actions compact">
            <button className="ghost-btn" onClick={() => void copyEffectsToAll()}><Copy size={15} /> Apply look to all</button>
            <button className="primary" disabled={!renderCount || batchPending} onClick={() => void exportAll()}>
              {batchPending ? <LoaderCircle size={16} className="spin" /> : <Download size={16} />}
              {batchPending ? 'Rendering MP4s…' : `Render MP4s (${renderCount})`}
            </button>
          </div>
        }>
          {discoveryWarnings.length > 0 && (
            <div className="notice discovery-warning" role="status">
              <CircleAlert size={18} />
              <div>{discoveryWarnings.map((warning, index) => <p key={`${index}-${warning}`}>{warning}</p>)}</div>
            </div>
          )}
          {candidates.length > renderedCount && (
            <div className="hint-bar" role="status">
              These are discovered cut points, not MP4 files yet. Click “Render MP4s” to create downloadable clips.
              {checked.length ? ` ${checked.length} selected clip(s) will render.` : ` No cards selected, so all ${candidates.length} moments will render.`}
            </div>
          )}
          {candidates.length === 0 ? <EmptyState icon={<Clapperboard size={30} />} title={discoveryWarnings.length ? 'No high-signal clips found' : 'No clips yet'} detail={discoveryWarnings.length ? 'The source did not contain enough distinct, evidence-backed moments for this request.' : 'Go to Viral settings and run Find viral moments to discover engaging moments.'} /> : (
            <>
              <div className="candidate-list">
                {candidates.map((clip, index) => {
                  const source = media.find((item) => item.id === clip.media_id);
                  const clipId = clip.id || '';
                  return (
                    <article className="candidate" key={clipId || index}>
                      <div className="candidate-preview">
                        {source?.thumbnail ? <img src={mediaUrl(source.thumbnail)} alt="" /> : <Film size={26} />}
                        <button className="play-overlay" onClick={() => window.open(mediaUrl(`/api/media/${clip.media_id}/stream`) + `#t=${clip.start}`, '_blank')}><Play size={18} /></button>
                      </div>
                      <div className="candidate-body">
                        <div className="candidate-head">
                          <input type="checkbox" checked={checked.includes(clipId)} onChange={() => setChecked((current) => current.includes(clipId) ? current.filter((id) => id !== clipId) : [...current, clipId])} />
                          <label className="candidate-title-field">
                            <span>Clip title</span>
                            <input
                              value={clip.title}
                              onChange={(event) => setCandidates((current) => current.map((item) => item.id === clipId ? { ...item, title: event.target.value } : item))}
                              onBlur={(event) => void saveCandidateText(clipId, { title: event.currentTarget.value })}
                              aria-label={`Edit title for clip ${index + 1}`}
                            />
                          </label>
                        </div>
                        <div className="candidate-meta">
                          <Pill tone={clip.score >= 75 ? 'green' : clip.score >= 55 ? 'amber' : 'muted'}>{Math.round(clip.score)} / 100</Pill>
                          <span>{formatClock(clip.start)} → {formatClock(clip.end)}</span>
                          <span>{Math.round(clip.end - clip.start)}s</span>
                          <span>{source?.title || clip.media_id}</span>
                        </div>
                        <div className="reasons">{clip.reasons.map((reason) => <Pill key={reason} tone="violet">{reason}</Pill>)}</div>
                        {clip.transcript && <p className="transcript">Source transcript: “{clip.transcript.slice(0, 180)}…”</p>}
                        <div className="candidate-actions">
                          <button className="chip-btn" onClick={() => openEditor(clipId)}><Scissors size={14} /> Edit</button>
                          <button className="chip-btn" onClick={() => renderOne(clip)}><Download size={14} /> Render</button>
                          <button className="chip-btn" onClick={() => openExport([clipId])}><Download size={14} /> Export</button>
                          {clip.output && <a className="chip-btn" href={mediaUrl('/media/file?path=' + encodeURIComponent(clip.output) + '&download=true')} download><Check size={14} /> Download MP4</a>}
                        </div>
                        {renderJobs[clipId] && <JobTracker jobId={renderJobs[clipId]} label="Rendering clip" onDone={(job) => {
                          if (job.status === 'done') {
                            notify('MP4 rendered — the Download MP4 button is ready below.');
                            if (job.result?.hardware) setHardwareByClip((current) => ({ ...current, [clipId]: job.result!.hardware as Record<string, unknown> }));
                            void refreshRenderedCandidates();
                          }
                          if (job.status === 'error') notify(job.error || job.message);
                          if (job.status === 'cancelled') notify('Clip rendering cancelled.');
                        }} />}
                        {hardwareByClip[clipId] && (
                          <div className="hardware-line">
                            <Cpu size={13} />
                            <span>{String((hardwareByClip[clipId].gpu as { name?: string })?.name || 'Hardware')} · CPU {String(hardwareByClip[clipId].cpu_percent ?? '—')}% · RAM {String(hardwareByClip[clipId].ram_used_gb ?? '—')} GB · {String(hardwareByClip[clipId].workers ?? 1)} workers</span>
                            <button className="chip-btn" onClick={() => void navigator.clipboard?.writeText(JSON.stringify(hardwareByClip[clipId], null, 2))}>Copy stats</button>
                          </div>
                        )}
                      </div>
                    </article>
                  );
                })}
              </div>
              {batchJob && <JobTracker jobId={batchJob} label="Rendering MP4s" onDone={(job) => {
                setBatchPending(false);
                if (job.status === 'done') {
                  const outputs = Array.isArray(job.result?.outputs) ? job.result.outputs : [];
                  void refreshRenderedCandidates();
                  const warnings = Array.isArray(job.result?.warnings) ? job.result.warnings as string[] : [];
                  const warningSummary = warnings.length ? ` ${warnings.length} warning(s): ${warnings[0]}` : '';
                  notify((outputs.length
                    ? `${outputs.length} MP4 clip(s) rendered — Download MP4 buttons are ready above.`
                    : 'Render finished, but no MP4 files were produced. Check that the source video is still available.') + warningSummary);
                }
                if (job.status === 'error') {
                  void refreshRenderedCandidates();
                  notify(job.error || job.message);
                }
                if (job.status === 'cancelled') notify('Batch rendering cancelled.');
              }} />}
            </>
          )}
          <div className="panel-actions"><button className="ghost-btn" onClick={() => setStep(2)}><ArrowLeft size={15} /> Back</button></div>
        </Panel>
      )}
      {step < 3 && <div className="hint-bar">Tip: local Gemma, Whisper and YOLOX/ByteTrack models power the pipeline; your source footage stays on this machine.</div>}
    </div>
  );
}

function RegionOverlay({ boxes, activeId, sourceAspect, onChange }: {
  boxes: RegionItem[]; activeId: string; sourceAspect: number; onChange: (box: Box) => void;
}) {
  const outerRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const [contentRect, setContentRect] = useState({ left: 0, top: 0, width: 100, height: 100 });
  const [drawing, setDrawing] = useState(false);
  const [start, setStart] = useState({ x: 0, y: 0 });
  const [draft, setDraft] = useState<Box | null>(null);

  useEffect(() => {
    const element = outerRef.current;
    if (!element) return;
    const update = () => {
      const bounds = element.getBoundingClientRect();
      if (!bounds.width || !bounds.height) return;
      const aspect = Number.isFinite(sourceAspect) && sourceAspect > 0 ? sourceAspect : 16 / 9;
      const containerAspect = bounds.width / bounds.height;
      const width = containerAspect > aspect ? bounds.height * aspect : bounds.width;
      const height = containerAspect > aspect ? bounds.height : bounds.width / aspect;
      setContentRect({ left: (bounds.width - width) / 2, top: (bounds.height - height) / 2, width, height });
    };
    update();
    const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(update) : null;
    observer?.observe(element);
    window.addEventListener('resize', update);
    return () => { observer?.disconnect(); window.removeEventListener('resize', update); };
  }, [sourceAspect]);

  const point = (event: React.PointerEvent) => {
    const rect = contentRef.current?.getBoundingClientRect();
    if (!rect) return { x: 0, y: 0 };
    return {
      x: Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width)),
      y: Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height)),
    };
  };
  const normalise = (a: { x: number; y: number }, b: { x: number; y: number }): Box => ({
    x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), w: Math.abs(a.x - b.x), h: Math.abs(a.y - b.y),
  });
  const rectStyle = (box: Box) => ({
    left: `${box.x * 100}%`, top: `${box.y * 100}%`, width: `${box.w * 100}%`, height: `${box.h * 100}%`,
  });

  return (
    <div className="region-overlay" ref={outerRef}>
      <div
        className="region-content"
        ref={contentRef}
        style={{ left: contentRect.left, top: contentRect.top, width: contentRect.width, height: contentRect.height }}
        onPointerDown={(event) => {
          if (!activeId || event.button !== 0) return;
          event.preventDefault();
          setDrawing(true);
          const p = point(event);
          setStart(p);
          setDraft({ ...p, w: 0, h: 0 });
          event.currentTarget.setPointerCapture(event.pointerId);
        }}
        onPointerMove={(event) => { if (drawing) setDraft(normalise(start, point(event))); }}
        onPointerUp={() => {
          setDrawing(false);
          if (draft && draft.w > 0.03 && draft.h > 0.03) onChange(draft);
          setDraft(null);
        }}
        onPointerCancel={() => { setDrawing(false); setDraft(null); }}
      >
        {boxes.map((item) => (
          <div key={item.id} className={`region-box ${item.id === activeId ? 'active' : ''}`} style={{ ...rectStyle(item.box), borderColor: item.color }}>
            <span style={{ background: item.color }}>{item.label} · {Math.round(item.box.w * 100)}×{Math.round(item.box.h * 100)}%</span>
          </div>
        ))}
        {draft && draft.w > 0 && <div className="region-box draft" style={rectStyle(draft)}><span>Drawing…</span></div>}
      </div>
    </div>
  );
}
