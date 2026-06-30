import type {
  CustomerHealthContext,
  ExcelExtractResult,
  HtmlExtractResult,
  QuestionnaireScoreResult
} from "../agents/csm_health_orchestrator/types.ts";
import { validateHealthInputs } from "./validation_service.ts";

export function buildCustomerHealthContext(input: {
  html: HtmlExtractResult;
  excel: ExcelExtractResult;
  questionnaire: QuestionnaireScoreResult;
}): CustomerHealthContext {
  const { html, excel, questionnaire } = input;
  const validation = validateHealthInputs(html, excel);

  return {
    identity: {
      organization_uuid: firstText(excel.organization_uuid, html.organization_uuid),
      organization_name: firstText(excel.organization_name, html.organization_name),
      customer_short_name: firstText(excel.customer_short_name, html.customer_short_name)
    },
    contract: {
      customer_star_level: excel.customer_star_level,
      customer_success: excel.customer_success,
      technical_support: excel.technical_support,
      rpa_renewal_stage: excel.rpa_renewal_stage,
      contract_start_date: excel.contract_start_date,
      days_to_expire: excel.days_to_expire,
      renewal_amount: excel.renewal_amount
    },
    usage: {
      total_advanced_accounts: firstNumber(html.total_advanced_accounts, excel.total_advanced_accounts),
      active_advanced_accounts: firstNumber(html.active_advanced_accounts, excel.active_advanced_accounts),
      active_basic_accounts: firstNumber(html.active_basic_accounts, excel.active_basic_accounts),
      current_month_non_debug_hours: html.current_month_non_debug_hours,
      half_year_normal_run_hours: html.half_year_normal_run_hours,
      half_year_total_run_hours: html.half_year_total_run_hours,
      normal_run_count: html.normal_run_count,
      total_run_count: html.total_run_count,
      unattended_run_hours: html.unattended_run_hours,
      total_run_hours: html.total_run_hours
    },
    apps: {
      current_month_new_apps: html.current_month_new_apps,
      half_year_new_apps: html.half_year_new_apps,
      active_apps_current_period: html.active_apps_current_period,
      top_apps_accumulated_hours: html.top_apps_accumulated_hours
    },
    operations: {
      robot_resource_scheduling_score: html.robot_resource_scheduling_score,
      ticket_summary: excel.ticket_summary ?? {
        open_ticket_count: 0,
        overdue_ticket_count: 0,
        high_priority_ticket_count: 0
      }
    },
    journey_and_business: {
      customer_journey_count: excel.customer_journey_count,
      customer_journey_content: excel.customer_journey_content,
      csm_subjective_risk: excel.csm_subjective_risk,
      csm_notes: excel.csm_notes,
      questionnaire_score: questionnaire.questionnaire_score
    },
    validation,
    source_payloads: {
      html_extracted: html,
      excel_extracted: excel,
      questionnaire
    }
  };
}

function firstText(...values: unknown[]): string {
  const value = values.find((candidate) => typeof candidate === "string" && candidate.trim() !== "");
  return typeof value === "string" ? value : "";
}

function firstNumber(...values: unknown[]): number | null | undefined {
  return values.find((candidate) => typeof candidate === "number" || candidate === null) as number | null | undefined;
}
