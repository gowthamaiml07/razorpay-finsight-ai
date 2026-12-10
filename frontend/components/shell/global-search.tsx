"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { CornerDownLeft, Search } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { ALL_NAV_ITEMS } from "@/lib/nav";
import { cn } from "@/lib/utils";

export function GlobalSearch() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const itemRefs = useRef<Array<HTMLButtonElement | null>>([]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen((value) => !value);
      }
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const normalized = query.trim().toLowerCase();
  const results = ALL_NAV_ITEMS.filter((item) => `${item.label} ${item.description}`.toLowerCase().includes(normalized));

  const openDialog = () => {
    setActiveIndex(0);
    setOpen(true);
  };
  const closeDialog = () => {
    setOpen(false);
    setQuery("");
    setActiveIndex(0);
  };
  const navigate = (href: string) => {
    closeDialog();
    router.push(href);
  };

  return (
    <>
      <button
        type="button"
        onClick={openDialog}
        className="flex h-9 w-full items-center gap-2 rounded-control border border-border bg-secondary px-3 text-left text-sm text-muted-foreground transition-colors hover:border-primary/30 hover:bg-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/30"
        aria-label="Open global search"
        aria-haspopup="dialog"
      >
        <Search className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span className="min-w-0 flex-1 truncate">Search modules...</span>
        <kbd className="hidden shrink-0 rounded border border-border bg-card px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground sm:block">Ctrl K</kbd>
      </button>

      <Dialog open={open} onOpenChange={(value) => { if (value) openDialog(); else closeDialog(); }}>
        <DialogContent className="top-[35%] max-w-xl p-0">
          <DialogHeader className="border-b border-border px-4 py-3">
            <DialogTitle className="text-sm">Global search</DialogTitle>
            <DialogDescription className="text-xs">Jump to workspace modules. Use arrow keys, Enter, or Escape.</DialogDescription>
          </DialogHeader>
          <div className="p-4 pt-3">
            <Input
              autoFocus
              aria-label="Search modules"
              placeholder="Try settlements, refunds, tax..."
              value={query}
              onChange={(event) => { setQuery(event.target.value); setActiveIndex(0); }}
              onKeyDown={(event) => {
                if (event.key === "ArrowDown") {
                  event.preventDefault();
                  setActiveIndex((i) => Math.min(i + 1, Math.max(results.length - 1, 0)));
                }
                if (event.key === "ArrowUp") {
                  event.preventDefault();
                  setActiveIndex((i) => Math.max(i - 1, 0));
                }
                if (event.key === "Enter" && results[activeIndex]) {
                  event.preventDefault();
                  navigate(results[activeIndex].href);
                }
              }}
            />
            <div className="thin-scrollbar mt-3 max-h-72 space-y-1 overflow-y-auto" role="listbox" aria-label="Search results">
              {results.length === 0 ? (
                <p className="px-2 py-6 text-center text-xs text-muted-foreground">No matching modules.</p>
              ) : (
                results.map((item, index) => {
                  const Icon = item.icon;
                  const active = index === activeIndex;
                  return (
                    <button
                      key={item.href}
                      ref={(el) => { itemRefs.current[index] = el; }}
                      type="button"
                      role="option"
                      aria-selected={active}
                      onMouseEnter={() => setActiveIndex(index)}
                      onClick={() => navigate(item.href)}
                      className={cn("flex w-full items-center gap-3 rounded-lg px-2.5 py-2 text-left transition-colors", active ? "bg-muted" : "hover:bg-muted/70")}
                    >
                      <span className="flex h-8 w-8 items-center justify-center rounded-md bg-primary-soft text-primary">
                        <Icon className="h-4 w-4" aria-hidden="true" />
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block text-sm font-medium text-foreground">{item.label}</span>
                        <span className="block truncate text-xs text-muted-foreground">{item.description}</span>
                      </span>
                      <CornerDownLeft className="h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
                    </button>
                  );
                })
              )}
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
