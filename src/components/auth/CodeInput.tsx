import React, { useEffect, useState } from 'react';
import { inputClass } from '../ui/styles';

const RESEND_SECONDS = 60;

/** The 6-digit code from the email, with a timed "send again". */
const CodeInput: React.FC<{
  value: string;
  onChange: (code: string) => void;
  onResend: () => void;
}> = ({ value, onChange, onResend }) => {
  const [secondsLeft, setSecondsLeft] = useState(RESEND_SECONDS);

  useEffect(() => {
    if (secondsLeft === 0) return;
    const timer = setTimeout(() => setSecondsLeft(secondsLeft - 1), 1000);
    return () => clearTimeout(timer);
  }, [secondsLeft]);

  return (
    <div>
      <label htmlFor="otp-code" className="block text-sm font-medium text-gray-300 mb-2">
        6-digit code from the email
      </label>
      <input
        id="otp-code"
        inputMode="numeric"
        autoComplete="one-time-code"
        required
        autoFocus
        pattern="[0-9]{6}"
        value={value}
        onChange={(event) => onChange(event.target.value.replace(/\D/g, '').slice(0, 6))}
        className={`${inputClass} !text-2xl text-center tracking-[0.4em] font-mono`}
      />
      <button
        type="button"
        disabled={secondsLeft > 0}
        onClick={() => {
          setSecondsLeft(RESEND_SECONDS);
          onResend();
        }}
        className="mt-2 min-h-[36px] text-sm text-blue-400 disabled:text-gray-400"
      >
        {secondsLeft > 0 ? `Send again in ${secondsLeft}s` : 'Send the code again'}
      </button>
    </div>
  );
};

export default CodeInput;
