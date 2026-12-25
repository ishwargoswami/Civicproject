import React, { useEffect, useRef, useState } from 'react';
import { Mic, Square } from 'lucide-react';
import {
  type Recognizer,
  SPEECH_LANGUAGES,
  type SpeechLanguage,
  createRecognizer,
  getSpeechLanguage,
  saveSpeechLanguage,
  speechProblem,
  speechText,
} from '../../utils/speech';

/** A microphone and its language. Shows nothing where the browser cannot listen. */
const VoiceInput: React.FC<{ onText: (text: string) => void; disabled?: boolean }> = ({
  onText,
  disabled,
}) => {
  const [isSupported] = useState(() => createRecognizer() !== null);
  const [language, setLanguage] = useState<SpeechLanguage>(getSpeechLanguage);
  const [isListening, setIsListening] = useState(false);
  const [problem, setProblem] = useState('');
  const recognizer = useRef<Recognizer | null>(null);

  useEffect(() => () => recognizer.current?.abort(), []);

  if (!isSupported) return null;

  const toggle = () => {
    if (isListening) {
      recognizer.current?.stop();
      return;
    }
    const next = createRecognizer();
    if (!next) return;
    next.lang = language;
    next.interimResults = false;
    next.onresult = ({ results }) => {
      const text = speechText(results);
      if (text) onText(text);
    };
    next.onerror = ({ error }) => setProblem(speechProblem(error));
    next.onend = () => setIsListening(false);
    recognizer.current = next;
    setProblem('');
    try {
      next.start();
      setIsListening(true);
    } catch {
      setProblem(speechProblem('unknown'));
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-2">
      <button
        type="button"
        onClick={toggle}
        disabled={disabled}
        aria-pressed={isListening}
        className={`min-h-[44px] px-3 inline-flex items-center gap-2 rounded-lg text-sm text-white disabled:opacity-50 ${
          isListening ? 'bg-red-600 hover:bg-red-700' : 'bg-white/10 hover:bg-white/20'
        }`}
      >
        {isListening ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
        {isListening ? 'Listening... press to stop' : 'Speak'}
      </button>
      <select
        aria-label="Language you speak"
        value={language}
        disabled={isListening}
        onChange={(event) => {
          const chosen = event.target.value as SpeechLanguage;
          setLanguage(chosen);
          saveSpeechLanguage(chosen);
        }}
        className="min-h-[44px] rounded-lg bg-slate-900 border border-white/15 px-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
      >
        {SPEECH_LANGUAGES.map(({ code, label }) => (
          <option key={code} value={code}>
            {label}
          </option>
        ))}
      </select>
      {problem && (
        <p role="alert" className="basis-full text-xs text-amber-300">
          {problem}
        </p>
      )}
    </div>
  );
};

export default VoiceInput;
