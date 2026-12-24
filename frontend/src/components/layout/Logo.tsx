export function LogoMark({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M7 17.5a4.5 4.5 0 0 1 .6-8.96A6 6 0 0 1 18.5 9.5 3.75 3.75 0 0 1 17.75 17.5H7z"
        stroke="currentColor" strokeWidth="1.9" strokeLinejoin="round" />
      <path d="M12.6 10.2 10 13.6h2.6l-1.2 2.9 3.4-4.3h-2.6l1.2-2z" fill="currentColor" />
    </svg>
  );
}

export function Brand() {
  return (
    <div className="brand">
      <div className="brand-logo"><LogoMark /></div>
      <div>
        <div className="brand-name">Cloud<span>Tech</span> 360</div>
        <div className="brand-tag">Admin & supervision IT</div>
      </div>
    </div>
  );
}
