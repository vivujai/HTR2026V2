// Seven growth stages, drawn as simple SVGs so there are no third-party assets.
export default function Plant({ stage, size = 160 }: { stage: number; size?: number }) {
  const s = Math.min(Math.max(stage, 1), 7);
  return (
    <svg viewBox="0 0 200 200" width={size} height={size} role="img" aria-label={`Plant stage ${s}`}>
      <ellipse cx="100" cy="185" rx={30 + s * 8} ry="8" fill="#e5dccb" />
      {s === 1 && (
        <>
          <ellipse cx="92" cy="150" rx="26" ry="32" fill="#b8643f" transform="rotate(-15 92 150)" />
          <path d="M100 120 C 100 90, 120 70, 150 66 C 150 90, 130 110, 100 120 Z" fill="#4caf50" />
          <path d="M100 120 C 90 100, 85 95, 80 90" stroke="#e7d36a" strokeWidth="10" fill="none" strokeLinecap="round" />
        </>
      )}
      {s === 2 && (
        <>
          <path d="M60 182 Q100 150 140 182 Z" fill="#8a5a3c" />
          <path d="M100 172 Q98 130 104 100" stroke="#4e8a3a" strokeWidth="7" fill="none" strokeLinecap="round" />
          <path d="M104 104 C 80 100, 66 84, 64 66 C 86 66, 102 82, 104 104 Z" fill="#6cbf4a" />
          <path d="M104 100 C 120 90, 140 90, 150 98 C 140 112, 118 112, 104 100 Z" fill="#5aa83e" />
        </>
      )}
      {s >= 3 && (
        <>
          <rect x={100 - s * 1.5} y={190 - 25 - s * 14} width={s * 3} height={25 + s * 14} rx="3" fill="#7a5233" />
          {Array.from({ length: s - 1 }).map((_, k) => {
            const y = 175 - 20 - k * (s * 14) / (s - 1);
            const r = 14 + s * 4 - k * 2;
            return (
              <g key={k}>
                <circle cx={100 - r * 0.7} cy={y} r={r} fill={k % 2 ? "#5aa83e" : "#4caf50"} />
                <circle cx={100 + r * 0.7} cy={y - 4} r={r} fill={k % 2 ? "#4caf50" : "#66bb6a"} />
              </g>
            );
          })}
          <circle cx="100" cy={190 - 25 - s * 14} r={12 + s * 4} fill="#6cbf4a" />
        </>
      )}
    </svg>
  );
}
