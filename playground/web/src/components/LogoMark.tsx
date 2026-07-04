/**
 * LogoMark — inline SVG monochrome waveform mark.
 * Five vertical rounded bars in white on a stone-900 square background,
 * replicating the `.vmark` look from the legacy index.html.
 * Heights: 7, 14, 18, 11, 5 px (tallest bar is center).
 */
export function LogoMark() {
  const bars = [7, 14, 18, 11, 5] as const
  return (
    <div className="w-10 h-10 rounded-xl bg-stone-900 flex items-center justify-center shrink-0">
      <div className="flex items-end gap-[2.5px] h-[18px]">
        {bars.map((h, idx) => (
          <div
            key={idx}
            className="w-[2.5px] rounded-[2px] bg-white"
            style={{ height: `${h}px` }}
          />
        ))}
      </div>
    </div>
  )
}
