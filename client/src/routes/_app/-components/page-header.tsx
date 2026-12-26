import { createContext, use, type ReactNode } from "react";
import { createPortal } from "react-dom";

/** The top bar of the app, or null until it is on the screen. */
export const TopBarContext = createContext<HTMLElement | null>(null);

interface PageHeaderProps {
  title: string;
  /** Buttons that act on what the page shows. */
  actions?: ReactNode;
}

/** Shows the title and the actions of the open page in the top bar of the app. */
export function PageHeader({ title, actions }: PageHeaderProps) {
  const topBar = use(TopBarContext);

  return (
    topBar &&
    createPortal(
      <>
        <h1 className="mr-auto min-w-0 truncate text-sm font-medium">
          {title}
        </h1>
        {actions}
      </>,
      topBar
    )
  );
}
