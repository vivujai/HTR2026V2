// GreenQuest wordmark: a leaf in a round badge plus a lowercase navy name.
export default function Logo({ className = "" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 font-extrabold tracking-tight text-navy-800 ${className}`}>
      <svg viewBox="0 0 32 32" className="h-[1.4em] w-[1.4em]" aria-hidden>
        <circle cx="16" cy="16" r="15" fill="#23246b" />
        <path d="M9 22c0-8 5-13 14-13 0 9-5 14-13 14l-1-1z" fill="#33c08d" />
        <path d="M10 22c3-4 6-7 10-9" stroke="#fff" strokeWidth="1.6" fill="none" strokeLinecap="round" />
      </svg>
      greenquest
    </span>
  );
}
