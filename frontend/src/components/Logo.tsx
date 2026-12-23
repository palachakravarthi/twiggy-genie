// A bowl with two wisps of steam rising out of it, the way a genie leaves a lamp.
export function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" role="img" aria-label="Twiggy Genie" className="logo">
      <rect width="48" height="48" rx="12" fill="#16202A" />
      <path d="M10 27h28c0 7-6 12-14 12S10 34 10 27z" fill="#F0B429" />
      <path
        d="M19 21c-3-3 3-5 0-9M28 21c-3-3 3-5 0-9"
        fill="none"
        stroke="#FAFAF6"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
    </svg>
  );
}
