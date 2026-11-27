interface Props {
  data: { label: string; value: number }[];
}

export default function Chart({ data }: Props) {
  const width = 320;
  const height = 160;
  const padX = 34;
  const padTop = 16;
  const padBottom = 30;

  const max = Math.max(...data.map((d) => d.value)) * 1.2 || 1;
  const innerW = width - padX - 12;
  const innerH = height - padTop - padBottom;
  const barW = Math.min(44, (innerW / data.length) * 0.5);

  return (
    <svg width="100%" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="График">
      {/* горизонтальная сетка */}
      {[0, 1, 2, 3, 4].map((i) => {
        const y = padTop + (innerH / 4) * i;
        return (
          <line
            key={i}
            x1={padX}
            y1={y}
            x2={width - 12}
            y2={y}
            stroke="#262c33"
            strokeWidth="1"
          />
        );
      })}

      {data.map((d, i) => {
        const x = padX + (innerW / data.length) * i + (innerW / data.length - barW) / 2;
        const h = (d.value / max) * innerH;
        const y = padTop + innerH - h;
        return (
          <g key={d.label}>
            <rect
              x={x}
              y={y}
              width={barW}
              height={h}
              rx="3"
              fill="#d4af37"
              opacity="0.9"
            />
            <text
              x={x + barW / 2}
              y={y - 6}
              textAnchor="middle"
              fill="#9ba1a7"
              fontSize="10"
            >
              {d.value.toLocaleString('ru-RU')}
            </text>
            <text
              x={x + barW / 2}
              y={height - 8}
              textAnchor="middle"
              fill="#6c737b"
              fontSize="10"
            >
              {d.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
