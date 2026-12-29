/** Fades out what scrolls under the top edge of the nearest positioned parent. */
export function TopFade() {
  return (
    <div
      aria-hidden
      className="pointer-events-none absolute inset-x-0 top-0 z-10 h-4 bg-linear-to-b from-background to-transparent"
    />
  );
}
