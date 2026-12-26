import type { ReactNode } from "react";

import { PageHeader } from "./page-header";

interface PageProps {
  title: string;
  /** Buttons that act on what the page shows. */
  actions?: ReactNode;
  children: ReactNode;
}

/** The layout shared by the pages of the app that scroll as a whole. */
export function Page({ title, actions, children }: PageProps) {
  return (
    <>
      <PageHeader title={title} actions={actions} />
      <main className="mx-auto flex w-full max-w-2xl flex-col gap-8 px-6 py-8">
        {children}
      </main>
    </>
  );
}
