export function formatINR(value: number | null | undefined, maximumFractionDigits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits,
  }).format(value);
}

export function formatNumber(value: number | null | undefined, maximumFractionDigits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("en-IN", {
    maximumFractionDigits,
  }).format(value);
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function riskLabel(status: string): string {
  const map: Record<string, string> = {
    critical: "Critical",
    low_stock: "Low Stock",
    healthy: "Healthy",
    overstock: "Overstock",
    slow_moving: "Slow Moving",
    insufficient_data: "Insufficient Data",
    discontinued: "Discontinued",
  };
  return map[status] ?? status;
}

export function riskDotClass(status: string): string {
  switch (status) {
    case "critical":
      return "bg-[#DC2626]";
    case "low_stock":
    case "slow_moving":
      return "bg-[#D97706]";
    case "healthy":
      return "bg-[#16A34A]";
    case "overstock":
      return "bg-[#2563EB]";
    default:
      return "bg-[#64748B]";
  }
}

export function riskTextClass(status: string): string {
  switch (status) {
    case "critical":
      return "text-[#DC2626]";
    case "low_stock":
    case "slow_moving":
      return "text-[#B45309]";
    case "healthy":
      return "text-[#15803D]";
    case "overstock":
      return "text-[#1D4ED8]";
    default:
      return "text-[#64748B]";
  }
}
