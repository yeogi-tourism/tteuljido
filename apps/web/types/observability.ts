export interface LlmUsageItem {
  date: string;
  feature: string;
  calls: number;
  inputTokens: number;
  outputTokens: number;
  estimatedCostUsd: string;
  p95LatencyMs: number;
  errors: number;
  retries: number;
  duplicateCalls: number;
  excessiveRetryRequests: number;
  budgetExceeded: boolean;
}

export interface LlmUsageAlert {
  code: "EXCESSIVE_RETRY" | "DAILY_BUDGET" | "DAILY_COST";
  date: string;
  feature: string | null;
  count: number | string;
}

export interface LlmUsageResponse {
  startDate: string;
  endDate: string;
  items: LlmUsageItem[];
  alerts: LlmUsageAlert[];
}

export interface ProposalQuality {
  placeExistenceRate: number;
  sourceAttributionRate: number;
  requiredFieldRate: number;
  scheduleConflictRate: number;
  evidenceClass: "sufficient" | "partial" | "none";
  unsupportedCoreStatements: string[];
  requiredFields: Record<string, boolean>;
  scenario: "requested" | "proactive";
  missingContentIds: string[];
  invalidEvidenceIds: string[];
}
