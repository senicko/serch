import "./open-tab-window.css";

/**
 * Makes the open tab a window in the tab bar, into which its content fades below the title.
 * Render it in every tab. The list of tabs has to be isolated and the tab itself must not be.
 */
export function OpenTabWindow() {
  return (
    <span
      aria-hidden
      className="open-tab-window pointer-events-none absolute inset-0 -z-20 hidden group-data-tab-selected/tab:block"
    >
      <span className="open-tab-shadow" />
    </span>
  );
}
