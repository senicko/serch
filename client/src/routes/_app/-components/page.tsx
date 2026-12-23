import type { ReactNode } from "react";

interface PageProps {
  title: string;
  /** Buttons that act on what the page shows. */
  actions?: ReactNode;
  children: ReactNode;
}

/** The layout shared by every page inside the app. */
export function Page({ title, actions, children }: PageProps) {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-col gap-8 px-6 py-8">
      <div className="flex items-center gap-2">
        <h1 className="mr-auto min-w-0 text-xl font-medium wrap-break-word">
          {title}
        </h1>
        {actions}
      </div>
      {children}
    </main>
  );
}
