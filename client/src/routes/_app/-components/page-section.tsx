import type { ReactNode } from "react";

interface PageSectionProps {
  title: string;
  /** Buttons that act on the section. */
  actions?: ReactNode;
  children: ReactNode;
}

/** A titled part of a page. */
export function PageSection({ title, actions, children }: PageSectionProps) {
  return (
    <section className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-medium">{title}</h2>
        {actions}
      </div>
      {children}
    </section>
  );
}
