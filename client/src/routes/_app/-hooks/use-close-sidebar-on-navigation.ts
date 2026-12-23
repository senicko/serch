import { useEffect } from "react";
import { useRouter } from "@tanstack/react-router";

import { useSidebar } from "@/components/ui/sidebar";

/** Closes the sidebar that covers the page on narrow screens once a page is opened. */
export function useCloseSidebarOnNavigation() {
  const router = useRouter();
  const { setOpenMobile } = useSidebar();

  useEffect(
    () => router.subscribe("onBeforeNavigate", () => setOpenMobile(false)),
    [router, setOpenMobile]
  );
}
