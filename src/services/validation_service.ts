import type { ExcelExtractResult, HtmlExtractResult, ValidationResult } from "../agents/csm_health_orchestrator/types.ts";

const CRITICAL_FIELDS = [
  "organization_uuid",
  "organization_name",
  "days_to_expire",
  "renewal_amount"
] as const;

export function validateHealthInputs(html: HtmlExtractResult, excel: ExcelExtractResult): ValidationResult {
  const missing_fields: string[] = [];
  const conflict_fields: Array<Record<string, unknown>> = [];
  const warnings: string[] = [];

  for (const field of CRITICAL_FIELDS) {
    if (isMissing((excel as Record<string, unknown>)[field]) && isMissing((html as Record<string, unknown>)[field])) {
      missing_fields.push(field);
    }
  }

  for (const field of ["organization_uuid", "organization_name", "customer_short_name"] as const) {
    const htmlValue = html[field];
    const excelValue = excel[field];
    if (!isMissing(htmlValue) && !isMissing(excelValue) && htmlValue !== excelValue) {
      conflict_fields.push({
        field,
        html_value: htmlValue,
        excel_value: excelValue,
        severity: field === "organization_uuid" || field === "organization_name" ? "high" : "medium"
      });
      warnings.push(`${field} differs between HTML and Excel extracts; manual review is required.`);
    }
  }

  for (const warning of html.warnings ?? []) warnings.push(`html: ${warning}`);
  for (const warning of excel.warnings ?? []) warnings.push(`excel: ${warning}`);

  return {
    missing_fields: dedupe(missing_fields),
    conflict_fields,
    warnings: dedupe(warnings)
  };
}

function isMissing(value: unknown): boolean {
  return value === undefined || value === null || value === "";
}

function dedupe<T>(values: T[]): T[] {
  return [...new Set(values)];
}
