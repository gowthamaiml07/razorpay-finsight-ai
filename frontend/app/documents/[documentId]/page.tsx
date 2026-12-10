"use client";

import { useParams } from "next/navigation";
import { DocumentDetail } from "@/components/documents/document-detail";

function decodeParam(value: string | string[] | undefined): string {
  const raw = Array.isArray(value) ? value[0] : value ?? "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export default function DocumentDetailPage() {
  const params = useParams<{ documentId: string }>();
  return <DocumentDetail documentId={decodeParam(params?.documentId)} />;
}
