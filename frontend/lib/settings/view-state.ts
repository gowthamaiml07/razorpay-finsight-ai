import {
  DEFAULT_SETTINGS_VIEW,
  SETTINGS_VIEWS,
  type SettingsView,
} from "@/lib/settings/constants";

export function parseSettingsView(value: string | string[] | null | undefined): SettingsView {
  const candidate = Array.isArray(value) ? value[0] : value;
  if (!candidate) return DEFAULT_SETTINGS_VIEW;
  return SETTINGS_VIEWS.includes(candidate as SettingsView) ? (candidate as SettingsView) : DEFAULT_SETTINGS_VIEW;
}

export function parseSettingsViewFromSearch(search: string): SettingsView {
  if (typeof URLSearchParams === "undefined") return DEFAULT_SETTINGS_VIEW;
  return parseSettingsView(new URLSearchParams(search).get("view"));
}

export function settingsViewHref(view: SettingsView): string {
  return `/settings?view=${encodeURIComponent(view)}`;
}

export function replaceSettingsView(search: string, view: SettingsView): string {
  const params = new URLSearchParams(search);
  params.set("view", view);
  const query = params.toString();
  return query ? `/settings?${query}` : "/settings";
}
