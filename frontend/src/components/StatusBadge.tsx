import React from "react";
import type { VerificationStatus } from "../types/api";

interface StatusBadgeProps {
  status: VerificationStatus | string | null | undefined;
  stale?: boolean;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, stale }) => {
  const normalised = (status || "UNREVIEWED").toUpperCase();
  let variant = "neutral";
  if (normalised === "SUPPORTED") variant = "supported";
  else if (normalised === "CONTRADICTED") variant = "contradicted";
  else if (normalised === "UNCERTAIN" || normalised === "UNREVIEWED") variant = "uncertain";
  else if (normalised === "WITHDRAWN") variant = "withdrawn";

  return (
    <span className={`ife-badge ${variant}`}>
      {normalised}
      {stale ? " · STALE" : ""}
    </span>
  );
};
