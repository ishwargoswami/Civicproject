/** The same file as the browser tab icon. The app name always stands next to it, so it needs no text. */
const Logo = ({ className }: { className: string }) => (
  <img src="/icons/logo.svg" alt="" width={48} height={48} className={`shrink-0 ${className}`} />
);

export default Logo;
