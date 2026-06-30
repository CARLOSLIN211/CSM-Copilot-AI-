import type { QuestionnaireQuestion, ResolvedCustomerStage } from "../agents/csm_health_orchestrator/types.ts";

const RENEWAL_QUESTIONS: QuestionnaireQuestion[] = [
  {
    id: "key_person_status",
    text: "当前主要对接人 / 关键人是否稳定？",
    type: "single",
    options: [
      { value: "stable", label: "稳定未变更" },
      { value: "changed_reconnected", label: "已变更且重新建联" },
      { value: "changed_not_reconnected", label: "已变更但未重新建联" },
      { value: "unclear_key_person", label: "关键人不明确" },
      { value: "unknown", label: "暂不清楚" }
    ]
  },
  {
    id: "automation_owner_status",
    text: "客户内部现在是否有人负责自动化项目？",
    type: "single",
    options: [
      { value: "clear_active", label: "有明确负责人且活跃" },
      { value: "clear_inactive", label: "有负责人但不活跃" },
      { value: "owner_changed", label: "负责人已变更" },
      { value: "no_owner", label: "暂无负责人" },
      { value: "unknown", label: "暂不清楚" }
    ]
  },
  {
    id: "app_build_status",
    text: "当前客户是否还有人在搭建或维护应用？",
    type: "single",
    options: [
      { value: "continuous_building", label: "持续搭建" },
      { value: "occasional_building", label: "偶尔搭建" },
      { value: "maintain_only", label: "只维护不新增" },
      { value: "no_builder", label: "基本没人搭建" },
      { value: "unknown", label: "暂不清楚" }
    ]
  },
  {
    id: "business_demand_status",
    text: "客户业务侧是否还在提出新需求？",
    type: "single",
    options: [
      { value: "continuous_demand", label: "持续提需求" },
      { value: "occasional_demand", label: "偶尔提需求" },
      { value: "no_demand", label: "基本不提需求" },
      { value: "demand_shelved", label: "需求被搁置" },
      { value: "unknown", label: "暂不清楚" }
    ]
  },
  {
    id: "value_recognition_status",
    text: "客户当前是否认可产品带来的价值？",
    type: "single",
    options: [
      { value: "clear_recognition", label: "明确认可" },
      { value: "basic_recognition", label: "基本认可" },
      { value: "weak_recognition", label: "价值感一般" },
      { value: "no_recognition", label: "不认可" },
      { value: "unknown", label: "暂不清楚" }
    ]
  },
  {
    id: "sales_relationship_status",
    text: "销售反馈当前客户客情如何？",
    type: "single",
    options: [
      { value: "good", label: "客情良好" },
      { value: "normal", label: "客情一般" },
      { value: "risky", label: "存在风险" },
      { value: "bad", label: "明确不佳" },
      { value: "not_synced", label: "暂未同步" }
    ]
  },
  {
    id: "upsell_signals",
    text: "当前是否发现明确扩展或增购机会？可多选",
    type: "multi",
    options: [
      { value: "account_expansion", label: "账号扩容" },
      { value: "robot_resource_expansion", label: "机器人资源扩容" },
      { value: "new_department_expansion", label: "新部门拓展" },
      { value: "ai_workos_opportunity", label: "AI / AI WorkOS 机会" },
      { value: "new_scenario", label: "新场景需求" },
      { value: "no_opportunity", label: "暂无机会" },
      { value: "unknown", label: "暂不清楚" }
    ]
  }
];

export function getQuestionnaireQuestions(stage: ResolvedCustomerStage): QuestionnaireQuestion[] {
  if (stage === "startup") {
    return RENEWAL_QUESTIONS;
  }
  return RENEWAL_QUESTIONS;
}
