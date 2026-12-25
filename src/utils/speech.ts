/**
 * Voice typing with what the browser already has: free, no account, no key.
 * Chrome and Edge send the sound to their own maker to turn it into text; our
 * server never receives it. Browsers without it simply show no microphone.
 */
export const SPEECH_LANGUAGES = [
  { code: 'gu-IN', label: 'ગુજરાતી' },
  { code: 'hi-IN', label: 'हिंदी' },
  { code: 'en-IN', label: 'English' },
] as const;

export type SpeechLanguage = (typeof SPEECH_LANGUAGES)[number]['code'];

interface SpeechResultEvent {
  results: ArrayLike<ArrayLike<{ transcript: string }>>;
}

export interface Recognizer {
  lang: string;
  interimResults: boolean;
  onresult: ((event: SpeechResultEvent) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  abort: () => void;
  stop: () => void;
}

type SpeechWindow = {
  SpeechRecognition?: new () => Recognizer;
  webkitSpeechRecognition?: new () => Recognizer;
};

export function createRecognizer(): Recognizer | null {
  if (typeof window === 'undefined') return null;
  const { SpeechRecognition, webkitSpeechRecognition } = window as unknown as SpeechWindow;
  const Engine = SpeechRecognition ?? webkitSpeechRecognition;
  return Engine ? new Engine() : null;
}

const LANGUAGE_KEY = 'speechLanguage';

export function getSpeechLanguage(): SpeechLanguage {
  try {
    const saved = localStorage.getItem(LANGUAGE_KEY);
    return SPEECH_LANGUAGES.find(({ code }) => code === saved)?.code ?? 'gu-IN';
  } catch {
    return 'gu-IN';
  }
}

export function saveSpeechLanguage(language: SpeechLanguage): void {
  try {
    localStorage.setItem(LANGUAGE_KEY, language);
  } catch {
    // Private mode: the choice lasts until the page is closed.
  }
}

export function speechText(results: SpeechResultEvent['results']): string {
  return Array.from(results, (result) => result[0].transcript).join('').trim();
}

export function speechProblem(code: string): string {
  if (code === 'aborted') return '';
  if (code === 'no-speech') return 'I heard nothing. Press the microphone and speak again.';
  if (code === 'not-allowed' || code === 'service-not-allowed') {
    return 'The microphone is blocked. Allow it in your browser, or type instead.';
  }
  if (code === 'audio-capture') return 'No microphone was found. Please type instead.';
  return 'Voice typing does not work here right now. Please type instead.';
}

/** Adds spoken words behind what is already written. */
export function appendSpeech(text: string, spoken: string, maxLength: number): string {
  return [text.trimEnd(), spoken].filter(Boolean).join(' ').slice(0, maxLength);
}
