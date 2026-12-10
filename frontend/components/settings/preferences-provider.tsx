"use client";

import { useSyncExternalStore, type ReactNode } from "react";
import { useEffect } from "react";
import {
  appearancePreferencesSchema,
  applyStoredPreferences,
  getPreferencesSnapshot,
  getServerPreferencesSnapshot,
  initializePreferences,
  PREFERENCES_STORAGE_KEY,
  subscribePreferences,
  type AppearancePreferences,
  type PreferencesSnapshot,
} from "@/lib/settings/preferences";

export function appearanceClassNames(appearance: AppearancePreferences): {
  shell: string;
  cards: string;
  table: string;
  motion: string;
} {
  return {
    shell: appearance.compact_layout ? "settings-shell-compact" : "settings-shell-default",
    cards: appearance.compact_layout ? "gap-3" : "gap-4",
    table: appearance.table_density === "compact" ? "text-xs" : "text-sm",
    motion: appearance.reduced_motion ? "transition-none" : "transition-colors",
  };
}

export function mergeAppearancePatch(
  current: AppearancePreferences,
  patch: Partial<AppearancePreferences>,
): AppearancePreferences {
  const parsed = appearancePreferencesSchema.partial().parse(patch);
  return { ...current, ...parsed };
}

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const snapshot: PreferencesSnapshot = useSyncExternalStore(
    subscribePreferences,
    getPreferencesSnapshot,
    getServerPreferencesSnapshot,
  );

  useEffect(() => {
    initializePreferences();
    const onStorage = (event: StorageEvent) => {
      if (event.key === PREFERENCES_STORAGE_KEY) applyStoredPreferences(event.newValue);
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  return <div data-preferences-version={snapshot.version}>{children}</div>;
}
