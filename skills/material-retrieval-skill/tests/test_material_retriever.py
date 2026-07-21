import sys
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR / "scripts"))

from material_retriever import recommend_materials  # noqa: E402


KB_MARKDOWN = """
# CSM Agent 资料推送索引库（仅含链接版）

## 启动期_启动会模板_AI驱动的自动化-财务0319.pptx
- ID：csm_material_006
- 适用周期：启动期
- 资料组：启动会模板
- 资料名称：AI驱动的自动化-财务0319.pptx
- 资料类型：PPT/演示文稿
- 服务场景：启动会/项目启动/客户培训
- 推荐触发条件：客户进入启动期；需要召开启动会；需要向客户统一项目目标和推进节奏
- 关键词：启动会、AI、启动会模板、AI驱动的自动化、财务0319、pptx
- 资料链接：https://example.com/startup.pptx
- 链接状态：可用
- 优先级：高

## 启动期_客户角色分工表_客户角色分工表
- ID：csm_material_007
- 适用周期：启动期
- 资料组：客户角色分工表
- 资料名称：客户角色分工表
- 资料类型：表格/表单模板
- 服务场景：项目组织搭建/客户协同/角色分工
- 推荐触发条件：客户项目角色不清晰；缺少业务负责人/IT负责人/验收人；启动期协同机制需要建立
- 关键词：角色分工、客户角色分工表
- 资料链接：https://example.com/roles
- 链接状态：可用
- 优先级：高

## 启动期_低活跃客户唤醒话术（标杆/场景）_服务方法论-风险客户促活
- ID：csm_material_008
- 适用周期：启动期
- 资料组：低活跃客户唤醒话术（标杆/场景）
- 资料名称：服务方法论-风险客户促活
- 资料类型：案例库/行业方案
- 服务场景：低活跃客户促活/风险客户唤醒
- 推荐触发条件：客户启动后低活跃；首场景推进缓慢；需要通过标杆案例或话术重新唤醒
- 关键词：低活跃、促活、风险客户、低活跃客户唤醒话术、服务方法论、风险客户促活
- 资料链接：https://example.com/activation
- 链接状态：可用
- 优先级：高

## 启动期_首场景确认表&推进表_RPA项目推进指南
- ID：csm_material_009
- 适用周期：启动期
- 资料组：首场景确认表&推进表
- 资料名称：RPA项目推进指南
- 资料类型：表格/表单模板
- 服务场景：首场景确认/需求收集/项目推进
- 推荐触发条件：客户需要确认首场景；需要收集和管理自动化需求；需要从需求到上线建立推进表
- 关键词：首场景、首场景确认表、推进表、RPA项目推进指南
- 资料链接：https://example.com/rpa-guide
- 链接状态：可用
- 优先级：高

## 启动期_首场景确认表&推进表_影刀RPA需求管理表-模板（飞书）
- ID：csm_material_010
- 适用周期：启动期
- 资料组：首场景确认表&推进表
- 资料名称：影刀RPA需求管理表-模板（飞书）
- 资料类型：表格/表单模板
- 服务场景：首场景确认/需求收集/项目推进
- 推荐触发条件：客户需要确认首场景；需要收集和管理自动化需求；需要从需求到上线建立推进表
- 关键词：需求管理、飞书、需求池、需求收集、首场景、首场景确认表、推进表
- 资料链接：https://example.com/demand-table
- 链接状态：需人工确认：URL疑似由多个链接拼接
- 优先级：高

## 启动期_首场景确认表&推进表_1.需求填报模板（模版）
- ID：csm_material_013
- 适用周期：启动期
- 资料组：首场景确认表&推进表
- 资料名称：1.需求填报模板（模版）
- 资料类型：表格/表单模板
- 服务场景：首场景确认/需求收集/项目推进
- 推荐触发条件：客户需要确认首场景；需要收集和管理自动化需求；需要从需求到上线建立推进表
- 关键词：首场景、首场景确认表、推进表、需求填报模板、模版
- 资料链接：https://example.com/demand-form
- 链接状态：可用
- 优先级：高

## 启动期_首场景确认表&推进表_2.需求说明书模板（流程详细操作手册）
- ID：csm_material_014
- 适用周期：启动期
- 资料组：首场景确认表&推进表
- 资料名称：2.需求说明书模板（流程详细操作手册）
- 资料类型：表格/表单模板
- 服务场景：首场景确认/需求收集/项目推进
- 推荐触发条件：客户需要确认首场景；需要收集和管理自动化需求；需要从需求到上线建立推进表
- 关键词：首场景、首场景确认表、推进表、需求说明书模板、流程详细操作手册
- 资料链接：https://example.com/spec-template
- 链接状态：可用
- 优先级：高

## 启动期_首场景确认表&推进表_官方 · 企业解决方案
- ID：csm_material_015
- 适用周期：启动期
- 资料组：首场景确认表&推进表
- 资料名称：官方 · 企业解决方案
- 资料类型：表格/表单模板
- 服务场景：首场景确认/需求收集/项目推进
- 推荐触发条件：客户需要确认首场景；需要收集和管理自动化需求；需要从需求到上线建立推进表
- 关键词：首场景、首场景确认表、推进表、官方、企业解决方案
- 资料链接：https://example.com/official-solution
- 链接状态：可用
- 优先级：高

## 全周期_速赢包/7天跑赢计划_影刀国内电商-速赢包
- ID：csm_material_001
- 适用周期：全周期
- 资料组：速赢包/7天跑赢计划
- 资料名称：影刀国内电商-速赢包
- 资料类型：资料链接
- 服务场景：快速启动/首场景验证/电商客户价值证明
- 推荐触发条件：客户希望快速看到效果；需要7天内完成首批场景验证；电商客户需要成熟场景包
- 关键词：速赢包、7天跑赢、电商、7天跑赢计划、影刀国内电商
- 资料链接：https://example.com/quick-win
- 链接状态：可用
- 优先级：中

## 全周期_千行百业用影刀_千行百业用影刀 栏目
- ID：csm_material_019
- 适用周期：全周期
- 资料组：千行百业用影刀
- 资料名称：千行百业用影刀 栏目
- 资料类型：案例库/行业方案
- 服务场景：行业案例推送/场景拓展
- 推荐触发条件：CSM需要按当前服务场景向客户推送对应资料
- 关键词：千行百业用影刀、栏目
- 资料链接：https://example.com/industry-cases
- 链接状态：可用
- 优先级：中

## 续费期_影刀报价单_芒可&影刀26年续费报价单.xlsx
- ID：csm_material_022
- 适用周期：续费期
- 资料组：影刀报价单
- 资料名称：芒可&影刀26年续费报价单.xlsx
- 资料类型：报价单/表格模板
- 服务场景：续费报价/增购报价/商务方案
- 推荐触发条件：客户进入商务报价阶段；需要续费报价或增购报价；需要年框协议模板
- 关键词：报价单、影刀报价单、芒可、影刀26年续费报价单、xlsx
- 资料链接：https://example.com/quotation
- 链接状态：可用
- 优先级：高

## 续费期_年度复盘总结模板_威露士｜影刀RPA 使用总结11-14
- ID：csm_material_024
- 适用周期：续费期
- 资料组：年度复盘总结模板
- 资料名称：威露士｜影刀RPA 使用总结11-14
- 资料类型：复盘/报告材料
- 服务场景：年度复盘/QBR/高层汇报/续费价值证明
- 推荐触发条件：需要做阶段性复盘；需要向客户展示成果；续费前需要强化价值认知
- 关键词：年度复盘、年度复盘总结模板、威露士、影刀RPA、使用总结11、14
- 资料链接：https://example.com/walch-qbr
- 链接状态：可用
- 优先级：高

## 续费期_年度复盘总结模板_CTO高层复盘-AI企业级架构规划分享
- ID：csm_material_025
- 适用周期：续费期
- 资料组：年度复盘总结模板
- 资料名称：CTO高层复盘-AI企业级架构规划分享
- 资料类型：复盘/报告材料
- 服务场景：年度复盘/QBR/高层汇报/续费价值证明
- 推荐触发条件：需要做阶段性复盘；需要向客户展示成果；续费前需要强化价值认知
- 关键词：年度复盘、AI、年度复盘总结模板、CTO高层复盘、AI企业级架构规划分享
- 资料链接：https://example.com/cto-review
- 链接状态：可用
- 优先级：高

## 续费期_年度复盘总结模板_陶陶居｜影刀项目QBR
- ID：csm_material_026
- 适用周期：续费期
- 资料组：年度复盘总结模板
- 资料名称：陶陶居｜影刀项目QBR
- 资料类型：复盘/报告材料
- 服务场景：年度复盘/QBR/高层汇报/续费价值证明
- 推荐触发条件：需要做阶段性复盘；需要向客户展示成果；续费前需要强化价值认知
- 关键词：QBR、年度复盘、年度复盘总结模板、陶陶居、影刀项目QBR
- 资料链接：https://example.com/qbr
- 链接状态：可用
- 优先级：高

## 续费期_年度复盘总结模板_薇因｜影刀项目Review
- ID：csm_material_027
- 适用周期：续费期
- 资料组：年度复盘总结模板
- 资料名称：薇因｜影刀项目Review
- 资料类型：复盘/报告材料
- 服务场景：年度复盘/QBR/高层汇报/续费价值证明
- 推荐触发条件：需要做阶段性复盘；需要向客户展示成果；续费前需要强化价值认知
- 关键词：Review、年度复盘、年度复盘总结模板、薇因、影刀项目Review
- 资料链接：https://example.com/review
- 链接状态：可用
- 优先级：高

## 续费期_年度复盘总结模板_【保姆级】如何通过年度复盘赢得客户高层心智（附PPT模板&参考话术）
- ID：csm_material_028
- 适用周期：续费期
- 资料组：年度复盘总结模板
- 资料名称：【保姆级】如何通过年度复盘赢得客户高层心智（附PPT模板&参考话术）
- 资料类型：PPT/演示文稿
- 服务场景：年度复盘/QBR/高层汇报/续费价值证明
- 推荐触发条件：需要做阶段性复盘；需要向客户展示成果；续费前需要强化价值认知
- 关键词：年度复盘、年度复盘总结模板、保姆级、附PPT模板、参考话术
- 资料链接：https://example.com/review-template
- 链接状态：可用
- 优先级：高

## 续费期_心得&方法论_续费案例-想降续客户的策反策略
- ID：csm_material_036
- 适用周期：续费期
- 资料组：心得&方法论
- 资料名称：续费案例-想降续客户的策反策略
- 资料类型：案例库/行业方案
- 服务场景：续费风险处理/异议应对/案例复盘/CSM能力提升
- 推荐触发条件：客户要求降价；客户以预算不足拖延续费；需要应对商务异议
- 关键词：续费案例、心得、方法论、想降续客户的策反策略、降价
- 资料链接：https://example.com/price-objection-case
- 链接状态：可用
- 优先级：中

## 续费期_心得&方法论_[续费案例]减购转增购
- ID：csm_material_038
- 适用周期：续费期
- 资料组：心得&方法论
- 资料名称：[续费案例]减购转增购
- 资料类型：案例库/行业方案
- 服务场景：续费风险处理/异议应对/案例复盘/CSM能力提升
- 推荐触发条件：客户计划减购；客户只想保留少量账号；需要从减购转向价值重建或增购
- 关键词：增购、续费案例、减购、心得、方法论、减购转增购
- 资料链接：https://example.com/downsell-to-upsell
- 链接状态：可用
- 优先级：中

## 续费期_心得&方法论_【续费】如何应对要求降价的客户
- ID：csm_material_040
- 适用周期：续费期
- 资料组：心得&方法论
- 资料名称：【续费】如何应对要求降价的客户
- 资料类型：方法论/指南
- 服务场景：续费风险处理/异议应对/案例复盘/CSM能力提升
- 推荐触发条件：客户要求降价；客户以预算不足拖延续费；需要应对商务异议
- 关键词：降价、心得、方法论、续费、如何应对要求降价的客户
- 资料链接：https://example.com/price-objection
- 链接状态：可用
- 优先级：中

## 续费期_心得&方法论_续费案例-某服饰品牌-客户成功半路接手，客户只想要续费一个账号
- ID：csm_material_043
- 适用周期：续费期
- 资料组：心得&方法论
- 资料名称：续费案例-某服饰品牌-客户成功半路接手，客户只想要续费一个账号
- 资料类型：案例库/行业方案
- 服务场景：续费风险处理/异议应对/案例复盘/CSM能力提升
- 推荐触发条件：客户计划减购；客户只想保留少量账号；需要从减购转向价值重建或增购
- 关键词：续费案例、服饰、心得、方法论、某服饰品牌、只续一个账号
- 资料链接：https://example.com/one-account
- 链接状态：可用
- 优先级：中
"""


class MaterialRetrieverTest(unittest.TestCase):
    def names_for_first_action(self, result: dict) -> list[str]:
        return [item["material_name"] for item in result["action_materials"][0]["matched_materials"]]

    def test_startup_first_scene_recommends_startup_materials(self) -> None:
        payload = {
            "customer_name": "启动客户",
            "customer_stage": "启动期",
            "service_recommendations": [
                {
                    "action_name": "首场景确认与推进",
                    "priority": "高",
                    "reason": "需要尽快完成首场景确认",
                    "trigger_indicators": ["需求未确认", "缺少推进表"],
                    "material_needs": ["需求管理表", "推进表", "案例"],
                }
            ],
        }
        result = recommend_materials(payload, KB_MARKDOWN)
        names = self.names_for_first_action(result)
        self.assertIn("RPA项目推进指南", names)
        self.assertIn("影刀RPA需求管理表-模板（飞书）", names)
        self.assertIn("1.需求填报模板（模版）", names)
        self.assertIn("2.需求说明书模板（流程详细操作手册）", names)
        self.assertNotIn("芒可&影刀26年续费报价单.xlsx", names)

    def test_startup_low_activity_recommends_activation_materials(self) -> None:
        payload = {
            "customer_name": "低活跃客户",
            "customer_stage": "启动期",
            "service_recommendations": [
                {
                    "action_name": "低活跃客户唤醒",
                    "trigger_indicators": ["无首场景", "活跃账号低", "推进缓慢"],
                    "material_needs": ["案例", "话术"],
                }
            ],
        }
        result = recommend_materials(payload, KB_MARKDOWN)
        names = self.names_for_first_action(result)
        self.assertIn("服务方法论-风险客户促活", names)
        self.assertIn("影刀国内电商-速赢包", names)
        self.assertIn("千行百业用影刀 栏目", names)
        self.assertIn("RPA项目推进指南", names)

    def test_renewal_qbr_recommends_review_materials(self) -> None:
        payload = {
            "customer_name": "续费客户",
            "customer_stage": "续费期",
            "service_recommendations": [
                {
                    "action_name": "年度复盘/QBR",
                    "trigger_indicators": ["需要续费价值证明", "需要高层汇报"],
                    "material_needs": ["PPT", "复盘模板", "高层汇报材料"],
                }
            ],
        }
        result = recommend_materials(payload, KB_MARKDOWN)
        names = self.names_for_first_action(result)
        self.assertIn("威露士｜影刀RPA 使用总结11-14", names)
        self.assertIn("CTO高层复盘-AI企业级架构规划分享", names)
        self.assertIn("陶陶居｜影刀项目QBR", names)
        self.assertIn("薇因｜影刀项目Review", names)
        self.assertIn("【保姆级】如何通过年度复盘赢得客户高层心智（附PPT模板&参考话术）", names)

    def test_renewal_discount_does_not_recommend_startup_template(self) -> None:
        payload = {
            "customer_name": "降价客户",
            "customer_stage": "续费期",
            "service_recommendations": [
                {
                    "action_name": "降价应对",
                    "trigger_indicators": ["客户要求降价", "预算不足", "减购风险"],
                    "material_needs": ["案例", "方法论"],
                }
            ],
        }
        result = recommend_materials(payload, KB_MARKDOWN)
        names = self.names_for_first_action(result)
        self.assertIn("【续费】如何应对要求降价的客户", names)
        self.assertIn("续费案例-想降续客户的策反策略", names)
        self.assertIn("[续费案例]减购转增购", names)
        self.assertNotIn("AI驱动的自动化-财务0319.pptx", names)

    def test_invalid_url_material_is_filtered_to_unmatched(self) -> None:
        kb = [
            {
                "id": "bad_001",
                "applicable_stage": "全周期",
                "material_group": "异常应用列表（取数）",
                "material_name": "自动化生产力报告",
                "material_type": "表格/表单模板",
                "service_scenario": "异常治理/运行稳定性分析/生产力报告取数",
                "trigger_conditions": "需要识别异常应用",
                "material_url": "鲲鲲链接同步获取",
                "link_status": "无链接",
                "priority": "高",
                "keywords": ["异常应用", "生产力报告"],
            }
        ]
        payload = {
            "customer_name": "异常客户",
            "customer_stage": "续费期",
            "service_recommendations": [{"action_name": "自动化生产力报告", "trigger_indicators": ["异常应用"]}],
        }
        result = recommend_materials(payload, kb)
        self.assertEqual(result["action_materials"], [])
        self.assertEqual(result["unmatched_actions"][0]["action_name"], "自动化生产力报告")


if __name__ == "__main__":
    unittest.main()
