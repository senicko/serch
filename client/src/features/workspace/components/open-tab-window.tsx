import "./open-tab-window.css";

/**
 * Makes the open tab a window in the tab bar, through which its content is visible below a readable title.
 * Render it in every tab. The list of tabs has to be isolated and the tab itself must not be.
 */
export function OpenTabWindow() {
  return (
    <span
      aria-hidden
      className="pointer-events-none hidden group-data-tab-selected/tab:contents"
    >
      <span className="open-tab-window absolute inset-0 -z-20" />
      <span className="absolute inset-x-2 top-1 -z-10 h-6 rounded-full bg-background blur-xs" />
    </span>
  );
}
