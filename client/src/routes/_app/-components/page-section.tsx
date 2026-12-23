import type { ReactNode } from "react";

interface PageSectionProps {
  title: string;
  children: ReactNode;
}

/** A titled part of a page. */
export function PageSection({ title, children }: PageSectionProps) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="font-medium">{title}</h2>
      {children}
    </section>
  );
}
