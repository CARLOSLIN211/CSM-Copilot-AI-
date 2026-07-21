export type CustomerStage = "startup" | "renewal" | "auto";
export type ResolvedCustomerStage = Exclude<CustomerStage, "auto">;

export interface CsmHealthOrchestratorInput {
  html_report_file: string;
  excel_file: string;
  customer_stage: CustomerStage;
  csm_user?: string;
  run_id?: string;
  questionnaire_answers?: Record<string, unknown>;
  material_template_config?: Record<string, string>;
  material_knowledge_base_file?: string;
  annual_review_options?: {
    output_dir?: string;
    product_update_blocks?: unknown[];
    case_reference_links?: string[];
  };
  quotation_input?: Record<string, unknown>;
}

export interface HtmlExtractResult {
  organization_uuid?: string;
  organization_name?: string;
  customer_short_name?: string;
  total_advanced_accounts?: number | null;
  active_advanced_accounts?: number | null;
  active_basic_accounts?: number | null;
  current_month_non_debug_hours?: number | null;
  half_year_normal_run_hours?: number | null;
  half_year_total_run_hours?: number | null;
  normal_run_count?: number | null;
  total_run_count?: number | null;
  unattended_run_hours?: number | null;
  total_run_hours?: number | null;
  current_month_new_apps?: number | null;
  half_year_new_apps?: number | null;
  active_apps_current_period?: number | null;
  top_apps_accumulated_hours?: number | null;
  robot_resource_scheduling_score?: number | null;
  raw_evidence?: Record<string, unknown>;
  warnings?: string[];
  [key: string]: unknown;
}

export interface ExcelExtractResult {
  organization_uuid?: string;
  organization_name?: string;
  customer_short_name?: string;
  customer_star_level?: string;
  customer_success?: string;
  technical_support?: string;
  rpa_renewal_stage?: string;
  contract_start_date?: string;
  days_to_expire?: number | null;
  renewal_amount?: number | null;
  customer_journey_count?: number | null;
  customer_journey_content?: string;
  csm_subjective_risk?: string | boolean;
  csm_notes?: string;
  ticket_summary?: {
    open_ticket_count?: number;
    overdue_ticket_count?: number;
    high_priority_ticket_count?: number;
  };
  raw_evidence?: Record<string, unknown>;
  warnings?: string[];
  [key: string]: unknown;
}

export interface QuestionnaireScore {
  score: number;
  max_score: number;
  confidence: "low" | "medium" | "high";
  summary: string;
}

export interface QuestionnaireScoreResult {
  stage: ResolvedCustomerStage;
  answers: Record<string, unknown>;
  questionnaire_score: QuestionnaireScore;
  warnings: string[];
  missing_fields: string[];
  is_valid: boolean;
  raw_result?: Record<string, unknown>;
}

export interface QuestionnaireOption {
  value: string;
  label: string;
}

export interface QuestionnaireQuestion {
  id: string;
  text: string;
  type: "single" | "multi";
  options: QuestionnaireOption[];
}

export interface QuestionnaireRunnerInput {
  stage: ResolvedCustomerStage;
  questions: QuestionnaireQuestion[];
}

export type QuestionnaireRunner = (
  input: QuestionnaireRunnerInput
) => Promise<Record<string, unknown>>;

export interface ValidationResult {
  missing_fields: string[];
  conflict_fields: Array<Record<string, unknown>>;
  warnings: string[];
}

export interface CustomerHealthContext {
  identity: {
    organization_uuid: string;
    organization_name: string;
    customer_short_name: string;
  };
  contract: {
    customer_star_level?: string;
    customer_success?: string;
    technical_support?: string;
    rpa_renewal_stage?: string;
    contract_start_date?: string;
    days_to_expire?: number | null;
    renewal_amount?: number | null;
  };
  usage: {
    total_advanced_accounts?: number | null;
    active_advanced_accounts?: number | null;
    active_basic_accounts?: number | null;
    current_month_non_debug_hours?: number | null;
    half_year_normal_run_hours?: number | null;
    half_year_total_run_hours?: number | null;
    normal_run_count?: number | null;
    total_run_count?: number | null;
    unattended_run_hours?: number | null;
    total_run_hours?: number | null;
  };
  apps: {
    current_month_new_apps?: number | null;
    half_year_new_apps?: number | null;
    active_apps_current_period?: number | null;
    top_apps_accumulated_hours?: number | null;
  };
  operations: {
    robot_resource_scheduling_score?: number | null;
    ticket_summary?: {
      open_ticket_count?: number;
      overdue_ticket_count?: number;
      high_priority_ticket_count?: number;
    };
  };
  journey_and_business: {
    customer_journey_count?: number | null;
    customer_journey_content?: string;
    csm_subjective_risk?: string | boolean;
    csm_notes?: string;
    questionnaire_score: QuestionnaireScore;
  };
  validation: ValidationResult;
  source_payloads: {
    html_extracted: HtmlExtractResult;
    excel_extracted: ExcelExtractResult;
    questionnaire: QuestionnaireScoreResult;
  };
}

export interface HealthScoreResult {
  organization_uuid: string;
  organization_name: string;
  customer_short_name: string;
  health_score: number;
  customer_health_type?: string;
  customer_health_type_cn?: string;
  dimension_scores: Record<string, unknown>;
  risk_signals?: string[];
  missing_fields: string[];
  conflict_fields: Array<Record<string, unknown>>;
  warnings?: string[];
  confidence_level?: string;
  raw_result?: Record<string, unknown>;
}

export interface ServiceActionPipelineOutput {
  reserved: boolean;
  enabled: boolean;
  generated: boolean;
  message: string;
  result?: unknown;
  warnings?: string[];
}

export interface AnnualReviewPipelineOutput {
  enabled: boolean;
  generated: boolean;
  message: string;
  result?: unknown;
  display_text?: string;
  warnings?: string[];
}

export interface MaterialRecommendationPipelineOutput {
  enabled: boolean;
  generated: boolean;
  skipped: boolean;
  message: string;
  result?: unknown;
  warnings?: string[];
}

export interface ServiceResultPipelineOutput {
  enabled: boolean;
  generated: boolean;
  skipped: boolean;
  message: string;
  result?: unknown;
  warnings?: string[];
}

export interface QuotationPipelineOutput {
  enabled: boolean;
  generated: boolean;
  skipped: boolean;
  message: string;
  result?: unknown;
  warnings?: string[];
}

export interface CsmHealthScoreOutput {
  run_id: string;
  organization_uuid: string;
  organization_name: string;
  customer_short_name: string;
  stage: ResolvedCustomerStage;
  health_score: {
    total_score: number;
    level?: string;
    dimension_scores: Record<string, unknown>;
  };
  questionnaire: {
    score: number;
    summary: string;
  };
  validation: ValidationResult;
  raw_extract_summary: {
    html_extract_success: boolean;
    excel_extract_success: boolean;
    questionnaire_success: boolean;
    score_success: boolean;
    service_action_success: boolean;
    material_retrieval_success: boolean;
    service_result_output_success: boolean;
    annual_review_success: boolean;
    quotation_success: boolean;
  };
  service_action_recommendation: ServiceActionPipelineOutput;
  material_recommendation: MaterialRecommendationPipelineOutput;
  service_result_output: ServiceResultPipelineOutput;
  annual_review_report: AnnualReviewPipelineOutput;
  renewal_quotation: QuotationPipelineOutput;
  intermediate_results: {
    customer_health_context: CustomerHealthContext;
    health_score_result: HealthScoreResult;
  };
}

export interface SkillAdapters {
  extractHtmlReport: (input: { filePath: string; stage?: ResolvedCustomerStage }) => Promise<HtmlExtractResult>;
  extractExcelReport: (input: { filePath: string; stage?: ResolvedCustomerStage }) => Promise<ExcelExtractResult>;
  scoreQuestionnaire: (input: {
    stage: ResolvedCustomerStage;
    answers: Record<string, unknown>;
    organization_uuid?: string;
    organization_name?: string;
  }) => Promise<QuestionnaireScoreResult>;
  scoreHealth: (input: CustomerHealthContext) => Promise<HealthScoreResult>;
}
