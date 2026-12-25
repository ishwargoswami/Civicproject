import { describe, expect, it } from 'vitest';
import { appendSpeech, createRecognizer, speechProblem, speechText } from './speech';
import { whatsAppLink } from './share';

describe('voice typing and sharing', () => {
  it('shows no microphone where the browser cannot listen', () => {
    expect(createRecognizer()).toBeNull();
  });

  it('adds spoken words behind the written ones and keeps the limit', () => {
    const results = [[{ transcript: 'મારા ઘર પાસે ' }], [{ transcript: 'કચરો છે' }]];
    expect(speechText(results)).toBe('મારા ઘર પાસે કચરો છે');
    expect(appendSpeech('Near temple ', 'big pothole', 100)).toBe('Near temple big pothole');
    expect(appendSpeech('', 'pothole', 100)).toBe('pothole');
    expect(appendSpeech('12345', '6789', 7)).toBe('12345 6');
  });

  it('explains a blocked microphone, and stays quiet when the person stopped', () => {
    expect(speechProblem('not-allowed')).toContain('blocked');
    expect(speechProblem('aborted')).toBe('');
    expect(speechProblem('network')).toContain('type instead');
  });

  it('keeps every sign of a summary in the WhatsApp link', () => {
    const link = whatsAppLink('**Mandvi: summary**\n- Not fixed & open: 3');
    expect(new URL(link).origin).toBe('https://wa.me');
    expect(new URL(link).searchParams.get('text')).toBe('*Mandvi: summary*\n- Not fixed & open: 3');
  });
});
