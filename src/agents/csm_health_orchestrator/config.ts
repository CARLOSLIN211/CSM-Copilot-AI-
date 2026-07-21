export interface CsmHealthOrchestratorConfig {
  enableServiceActionRecommendation: boolean;
  serviceActionDryRun: boolean;
  enableMaterialRetrieval: boolean;
  enableServiceResultOutput: boolean;
  enableAnnualReviewReport: boolean;
  enableRenewalQuotation: boolean;
  outputDir: string;
}

export const CSM_HEALTH_ORCHESTRATOR_CONFIG: CsmHealthOrchestratorConfig = {
  enableServiceActionRecommendation: true,
  serviceActionDryRun: true,
  enableMaterialRetrieval: true,
  enableServiceResultOutput: true,
  enableAnnualReviewReport: true,
  enableRenewalQuotation: false,
  outputDir: "src/outputs/csm-health-score"
};
