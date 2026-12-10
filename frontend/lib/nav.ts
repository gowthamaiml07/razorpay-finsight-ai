import {
  Activity,
  Bell,
  BookOpenCheck,
  Bot,
  FileSearch,
  FileText,
  Gauge,
  GitCompare,
  ShieldAlert,
  LayoutDashboard,
  RotateCcw,
  Settings,
  ShieldCheck,
  WalletCards,
  type LucideIcon,
} from "lucide-react";

export type NavItem = {
  label: string;
  href: string;
  icon: LucideIcon;
  description: string;
};

export const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard, description: "Financial overview" },
  { label: "Settlement Explorer", href: "/settlements", icon: WalletCards, description: "Payout reconciliation" },
  { label: "Transactions", href: "/transactions", icon: Activity, description: "Payment activity" },
  { label: "Invoices", href: "/invoices", icon: FileText, description: "Billing documents" },
  { label: "Refunds", href: "/refunds", icon: RotateCcw, description: "Refund tracking" },
  { label: "Tax & Compliance", href: "/tax", icon: ShieldCheck, description: "GST and filings" },
  { label: "Documents", href: "/documents", icon: FileSearch, description: "Document processing and evidence" },
  { label: "Reports", href: "/reports", icon: Gauge, description: "Scheduled insights" },
  { label: "Reconciliation", href: "/reconciliation", icon: GitCompare, description: "Expected vs actual payouts" },
  { label: "Alerts", href: "/alerts", icon: Bell, description: "Anomalies and risks" },
];

export const SECONDARY_NAV_ITEMS: NavItem[] = [
  { label: "Settings", href: "/settings", icon: Settings, description: "Workspace preferences" },
];

export const KNOWLEDGE_NAV_ITEM: NavItem = {
  label: "Knowledge & Evidence",
  href: "/knowledge",
  icon: BookOpenCheck,
  description: "RAG retrieval and financial evidence",
};

export const ASSISTANT_NAV_ITEM: NavItem = {
  label: "AI Assistant",
  href: "/assistant",
  icon: Bot,
  description: "Persistent evidence-grounded financial assistant",
};

export const GUARD_NAV_ITEM: NavItem = {
  label: "Hallucination Guard",
  href: "/guard",
  icon: ShieldAlert,
  description: "Financial claim verification and evidence integrity.",
};

export const ALL_NAV_ITEMS = [
  ...NAV_ITEMS,
  ...SECONDARY_NAV_ITEMS,
  KNOWLEDGE_NAV_ITEM,
  ASSISTANT_NAV_ITEM,
  GUARD_NAV_ITEM,
];

export function getNavItem(pathname: string): NavItem | undefined {
  const path = pathname.split("?")[0].replace(/\/+$/, "") || "/";
  return [...ALL_NAV_ITEMS]
    .sort((left, right) => right.href.length - left.href.length)
    .find((item) => path === item.href || path.startsWith(`${item.href}/`));
}
