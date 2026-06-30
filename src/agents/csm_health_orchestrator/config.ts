export interface CsmHealthOrchestratorConfig {
  enableServiceActionRecommendation: boolean;
  serviceActionDryRun: boolean;
  enableAnnualReviewReport: boolean;
  enableRenewalQuotation: boolean;
  outputDir: string;
}

export const CSM_HEALTH_ORCHESTRATOR_CONFIG: CsmHealthOrchestratorConfig = {
  enableServiceActionRecommendation: true,
  serviceActionDryRun: true,
  enableAnnualReviewReport: true,
  enableRenewalQuotation: false,
  outputDir: "src/outputs/csm-health-score"
};
