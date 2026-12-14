import React from "react";

export type AquaVariant = "ocean" | "medium" | "ice" | "aqua" | "frosted" | "warning" | "success" | "critical";

interface AquaCardProps {
  variant?: AquaVariant;
  interactive?: boolean;
  waves?: boolean;
  className?: string;
  children: React.ReactNode;
  onClick?: () => void;
}

const VARIANT_CLASSES: Record<AquaVariant, string> = {
  ocean: "aqua-card-ocean",
  medium: "aqua-card-medium",
  ice: "aqua-card-ice",
  aqua: "aqua-card-aqua",
  frosted: "aqua-frosted",
  warning: "aqua-frosted border-t-2 border-t-[#D97706]",
  success: "aqua-frosted border-t-2 border-t-[#16A34A]",
  critical: "aqua-frosted border-t-2 border-t-[#DC2626]",
};

export const AquaCard: React.FC<AquaCardProps> = ({
  variant = "frosted",
  interactive = false,
  className = "",
  children,
  onClick,
}) => {
  const hoverCls = interactive ? "aqua-frosted-interactive cursor-pointer" : "";

  return (
    <div
      onClick={onClick}
      className={`relative overflow-hidden ${VARIANT_CLASSES[variant]} ${hoverCls} ${className}`}
    >
      {children}
    </div>
  );
};
