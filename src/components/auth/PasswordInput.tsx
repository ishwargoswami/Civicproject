import React, { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { inputClass } from '../ui/styles';

const PasswordInput: React.FC<{
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  isNew?: boolean;
}> = ({ id, label, value, onChange, isNew = false }) => {
  const [isVisible, setIsVisible] = useState(false);
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-medium text-gray-300 mb-2">
        {label}
      </label>
      <div className="relative">
        <input
          id={id}
          type={isVisible ? 'text' : 'password'}
          autoComplete={isNew ? 'new-password' : 'current-password'}
          required
          minLength={isNew ? 8 : undefined}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className={`${inputClass} !pr-12`}
        />
        <button
          type="button"
          onClick={() => setIsVisible(!isVisible)}
          aria-label={isVisible ? 'Hide password' : 'Show password'}
          className="absolute right-0 top-0 h-11 w-11 flex items-center justify-center text-gray-400 hover:text-white"
        >
          {isVisible ? <EyeOff className="h-5 w-5" /> : <Eye className="h-5 w-5" />}
        </button>
      </div>
      {isNew && <p className="mt-1 text-xs text-gray-400">At least 8 characters, not only numbers.</p>}
    </div>
  );
};

export default PasswordInput;
