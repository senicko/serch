import { useEffect, useEffectEvent } from "react";
import { useRouter } from "@tanstack/react-router";

/** Calls a function each time the user is about to go to another page. */
export function useBeforeNavigation(onNavigate: () => void) {
  const router = useRouter();
  const handleNavigate = useEffectEvent(onNavigate);

  useEffect(
    () => router.subscribe("onBeforeNavigate", () => handleNavigate()),
    [router]
  );
}
