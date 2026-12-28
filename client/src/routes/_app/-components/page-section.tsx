import type { ReactNode } from "react";

interface PageSectionProps {
  title: string;
  /** Buttons that act on what the section shows. */
  actions?: ReactNode;
  children: ReactNode;
}

/** A titled part of a page. */
export function PageSection({ title, actions, children }: PageSectionProps) {
  return (
    <section className="flex flex-col gap-3">
      <div className="flex min-h-7 items-center justify-between gap-4">
        <h2 className="font-medium">{title}</h2>
        {actions}
      </div>
      {children}
    </section>
  );
}
