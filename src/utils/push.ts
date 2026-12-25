import { sessionUserId } from '../services/apiClient';
import { notificationsAPI } from '../services/realApi';

/**
 * Notifications on this phone, also when the app is closed.
 * - `install`: an iPhone allows them only for an app on the home screen
 * - `blocked`: the person said no, and only the phone's own settings can undo that
 */
export type PushStatus = 'unsupported' | 'install' | 'blocked' | 'off' | 'on';

/** The account that switched them on here, so that they come back after signing in again. */
const WANTED_BY = 'phoneNotificationsFor';

function decodeKey(key: string) {
  const text = atob(key.replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(text, (letter) => letter.charCodeAt(0));
}

const isSupported = () =>
  'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;

async function currentSubscription() {
  if (!isSupported()) return null;
  const registration = await navigator.serviceWorker.getRegistration();
  return (await registration?.pushManager.getSubscription()) ?? null;
}

export async function getPushStatus(): Promise<PushStatus> {
  // Only Safari on iPhone and iPad has this value: false means not opened from the home screen.
  if ((navigator as Navigator & { standalone?: boolean }).standalone === false) return 'install';
  if (!isSupported() || !(await navigator.serviceWorker.getRegistration())) return 'unsupported';
  if (Notification.permission === 'denied') return 'blocked';
  return Notification.permission === 'granted' && (await currentSubscription()) ? 'on' : 'off';
}

async function signUpThisPhone() {
  const registration = await navigator.serviceWorker.ready;
  const key = decodeKey((await notificationsAPI.getPushKey()).data.publicKey);
  let subscription = await registration.pushManager.getSubscription();
  const known = new Uint8Array(subscription?.options.applicationServerKey ?? []);
  if (subscription && String(known) !== String(key)) {
    await subscription.unsubscribe(); // made for an older key of our server
    subscription = null;
  }
  subscription ??= await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: key,
  });
  await notificationsAPI.addPhone(subscription.toJSON());
}

/** Call it from a click: browsers ignore the question otherwise. */
export async function turnOnPush(): Promise<PushStatus> {
  if ((await Notification.requestPermission()) !== 'granted') return getPushStatus();
  await signUpThisPhone();
  localStorage.setItem(WANTED_BY, String(sessionUserId()));
  return 'on';
}

export async function turnOffPush(): Promise<PushStatus> {
  localStorage.removeItem(WANTED_BY);
  const subscription = await currentSubscription();
  if (subscription) {
    // Without internet the server finds out when it next tries this phone.
    await notificationsAPI.removePhone(subscription.endpoint).catch(() => undefined);
    await subscription.unsubscribe();
  }
  return 'off';
}

/** Runs when the app opens and when somebody signs in or out. */
export async function keepPushInStep(): Promise<void> {
  try {
    const userId = sessionUserId();
    const isWanted = userId !== null && localStorage.getItem(WANTED_BY) === String(userId);
    if (isWanted && isSupported() && Notification.permission === 'granted') {
      await signUpThisPhone();
    } else if (!isWanted) {
      // The next person on this phone must not get them.
      await (await currentSubscription())?.unsubscribe();
    }
  } catch {
    // No internet: the next start tries again.
  }
}
