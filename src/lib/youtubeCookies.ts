export type YouTubeCookieBrowser =
  | '' | 'brave' | 'chrome' | 'chromium' | 'edge' | 'firefox' | 'opera' | 'safari' | 'vivaldi' | 'whale';

export const YOUTUBE_COOKIE_BROWSERS: Array<{ value: YouTubeCookieBrowser; label: string }> = [
  { value: '', label: 'Do not use browser cookies' },
  { value: 'safari', label: 'Safari' },
  { value: 'chrome', label: 'Google Chrome' },
  { value: 'firefox', label: 'Firefox' },
  { value: 'brave', label: 'Brave' },
  { value: 'edge', label: 'Microsoft Edge' },
  { value: 'chromium', label: 'Chromium' },
  { value: 'vivaldi', label: 'Vivaldi' },
  { value: 'opera', label: 'Opera' },
  { value: 'whale', label: 'Whale' },
];

const COOKIE_BROWSER_PREFERENCE = 'aifreeclip.youtubeCookieBrowser';
const COOKIE_BROWSER_LABELS = Object.fromEntries(
  YOUTUBE_COOKIE_BROWSERS.filter((browser) => browser.value).map((browser) => [browser.value, browser.label]),
) as Partial<Record<Exclude<YouTubeCookieBrowser, ''>, string>>;

export function savedYouTubeCookieBrowser(): YouTubeCookieBrowser {
  try {
    const saved = localStorage.getItem(COOKIE_BROWSER_PREFERENCE) || '';
    return YOUTUBE_COOKIE_BROWSERS.some((browser) => browser.value === saved) ? saved as YouTubeCookieBrowser : '';
  } catch { return ''; }
}

export function saveYouTubeCookieBrowser(browser: YouTubeCookieBrowser): void {
  try {
    if (browser) localStorage.setItem(COOKIE_BROWSER_PREFERENCE, browser);
    else localStorage.removeItem(COOKIE_BROWSER_PREFERENCE);
  } catch { /* browser preference is optional */ }
}

export function formatYouTubeDownloadError(message: string, browser: YouTubeCookieBrowser): string {
  const browserName = browser ? COOKIE_BROWSER_LABELS[browser] || browser : '';
  if (/sign in to confirm|not a bot|cookies-from-browser/i.test(message)) {
    return browserName
      ? `YouTube still requires verification. Sign in to YouTube in ${browserName} and retry. If cookie access fails, close ${browserName} first.`
      : 'YouTube blocked this anonymous download. In Downloader, choose the browser where you are signed in to YouTube, then retry.';
  }
  if (/failed to load cookies|could not find .*cookies|cookies database/i.test(message)) {
    return browserName
      ? `Could not read ${browserName} cookies. Confirm it is installed and signed in to YouTube; close the browser and retry.`
      : 'Could not read browser cookies. Choose a browser signed in to YouTube in Downloader, then retry.';
  }
  if (/requested format is not available|no video formats found/i.test(message)) {
    return browserName
      ? `No compatible format was returned. In Downloader, try a different browser or choose “Do not use browser cookies”, then retry. YouTube may temporarily restrict available formats.`
      : 'No compatible format was returned. If this is YouTube, try a signed-in browser or retry later; YouTube may temporarily restrict available formats.';
  }
  return message;
}
