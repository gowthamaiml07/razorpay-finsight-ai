export function parseRupeesInputToPaise(value: string): number | null {
  const normalized = value.replace(/[₹,\s]/g, "");
  if (!/^\d{1,15}(?:\.\d{1,2})?$/.test(normalized)) return null;
  const [rupees, paise = ""] = normalized.split(".");
  const amount = BigInt(rupees) * 100n + BigInt(paise.padEnd(2, "0"));
  if (amount > BigInt(Number.MAX_SAFE_INTEGER)) return null;
  return Number(amount);
}

export function parsePercentToBps(value: string): number | null {
  const normalized = value.replace(/[%,\s]/g, "");
  const match = /^(\d{1,3})(?:\.(\d{1,2}))?$/.exec(normalized);
  if (!match) return null;
  const whole = BigInt(match[1]);
  const fraction = BigInt((match[2] ?? "").padEnd(2, "0"));
  const bps = whole * 100n + fraction;
  if (bps > 10_000n) return null;
  return Number(bps);
}

export function roundHalfUp(numerator: bigint, denominator: bigint): bigint {
  if (denominator <= 0n) throw new Error("Denominator must be positive.");
  if (numerator < 0n) return -((-numerator + denominator / 2n) / denominator);
  return (numerator + denominator / 2n) / denominator;
}

export type InvoiceLinePreviewInput = {
  description: string;
  quantity: number;
  unitPricePaise: number;
  discountPaise: number;
  taxRateBps: number;
};

export type InvoiceLinePreview = {
  netPaise: number;
  taxPaise: number;
  totalPaise: number;
};

export type InvoicePreview = {
  lines: InvoiceLinePreview[];
  subtotalPaise: number;
  discountPaise: number;
  taxPaise: number;
  totalPaise: number;
};

export function computeLinePreview(line: InvoiceLinePreviewInput): InvoiceLinePreview | null {
  if (!Number.isSafeInteger(line.quantity) || line.quantity < 1) return null;
  if (!Number.isSafeInteger(line.unitPricePaise) || line.unitPricePaise <= 0) return null;
  if (!Number.isSafeInteger(line.discountPaise) || line.discountPaise < 0) return null;
  if (!Number.isSafeInteger(line.taxRateBps) || line.taxRateBps < 0 || line.taxRateBps > 10_000) return null;
  const subtotal = BigInt(line.quantity) * BigInt(line.unitPricePaise);
  const discount = BigInt(line.discountPaise);
  if (discount > subtotal) return null;
  const net = subtotal - discount;
  const tax = roundHalfUp(net * BigInt(line.taxRateBps), 10_000n);
  const total = net + tax;
  if (total > BigInt(Number.MAX_SAFE_INTEGER)) return null;
  return {
    netPaise: Number(net),
    taxPaise: Number(tax),
    totalPaise: Number(total),
  };
}

export function computeInvoicePreview(lines: InvoiceLinePreviewInput[]): InvoicePreview | null {
  const computed = lines.map(computeLinePreview);
  if (computed.some((line) => line === null)) return null;
  const subtotalPaise = lines.reduce((sum, line) => sum + line.quantity * line.unitPricePaise, 0);
  const discountPaise = lines.reduce((sum, line) => sum + line.discountPaise, 0);
  const taxPaise = computed.reduce((sum, line) => sum + (line?.taxPaise ?? 0), 0);
  const totalPaise = computed.reduce((sum, line) => sum + (line?.totalPaise ?? 0), 0);
  if (![subtotalPaise, discountPaise, taxPaise, totalPaise].every(Number.isSafeInteger)) return null;
  return {
    lines: computed as InvoiceLinePreview[],
    subtotalPaise,
    discountPaise,
    taxPaise,
    totalPaise,
  };
}

export function invoiceFormToApiItems(
  items: {
    description: string;
    quantity: string;
    unitPrice: string;
    discount: string;
    taxRate: string;
  }[],
): { description: string; quantity: number; unit_price_paise: number; discount_paise: number; tax_rate_bps: number }[] | null {
  const parsed = items.map((item) => {
    const quantity = Number(item.quantity);
    const unitPricePaise = parseRupeesInputToPaise(item.unitPrice);
    const discountPaise = parseRupeesInputToPaise(item.discount || "0");
    const taxRateBps = parsePercentToBps(item.taxRate || "0");
    const subtotal =
      unitPricePaise !== null && Number.isSafeInteger(quantity) && quantity >= 1
        ? BigInt(quantity) * BigInt(unitPricePaise)
        : 0n;
    if (
      !Number.isSafeInteger(quantity) ||
      quantity < 1 ||
      unitPricePaise === null ||
      unitPricePaise <= 0 ||
      discountPaise === null ||
      discountPaise < 0 ||
      taxRateBps === null ||
      subtotal > BigInt(Number.MAX_SAFE_INTEGER) ||
      BigInt(discountPaise) > subtotal
    ) {
      return null;
    }
    return {
      description: item.description.trim(),
      quantity,
      unit_price_paise: unitPricePaise,
      discount_paise: discountPaise,
      tax_rate_bps: taxRateBps,
    };
  });
  if (parsed.some((item) => item === null)) return null;
  return parsed as {
    description: string;
    quantity: number;
    unit_price_paise: number;
    discount_paise: number;
    tax_rate_bps: number;
  }[];
}

export function toApiTimestamp(value: string): string | null {
  const parsed = Date.parse(value);
  if (Number.isNaN(parsed)) return null;
  return new Date(parsed).toISOString();
}

export function formatBpsPercent(value: number): string {
  return `${(value / 100).toFixed(2)}%`;
}
