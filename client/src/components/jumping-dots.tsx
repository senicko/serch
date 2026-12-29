const DELAYS_MS = [-300, -150, 0];

/** Three dots that jump one after another while something is in progress, sized like an icon. */
export function JumpingDots() {
  return (
    <span
      aria-hidden="true"
      className="flex size-4 items-center justify-center gap-0.5"
    >
      {DELAYS_MS.map((delay) => (
        // A jump is a quarter of the height, so each dot sits in a taller box.
        <span
          key={delay}
          className="flex h-full animate-bounce items-center pt-1 motion-reduce:animate-none motion-reduce:pt-0"
          style={{ animationDelay: `${delay}ms` }}
        >
          <span className="size-[3px] rounded-full bg-current" />
        </span>
      ))}
    </span>
  );
}
