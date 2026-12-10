import { describe, expect, it } from "vitest";
import { appearanceClassNames, mergeAppearancePatch } from "@/components/settings/preferences-provider";
import { appearancePreferencesSchema } from "@/lib/settings/preferences";

describe("phase 15 appearance helpers", () => {
  it("maps compact layout and reduced motion to deterministic classes", () => {
    const appearance = appearancePreferencesSchema.parse({ compact_layout: true, reduced_motion: true, table_density: "compact" });
    expect(appearanceClassNames(appearance)).toEqual({
      shell: "settings-shell-compact",
      cards: "gap-3",
      table: "text-xs",
      motion: "transition-none",
    });
  });

  it("rejects dark theme patches and merges valid options", () => {
    const current = appearancePreferencesSchema.parse({});
    expect(() => mergeAppearancePatch(current, { theme: "dark" as never })).toThrow();
    expect(mergeAppearancePatch(current, { compact_layout: true, sidebar: "collapsed" })).toMatchObject({
      theme: "light",
      compact_layout: true,
      sidebar: "collapsed",
    });
  });
});
