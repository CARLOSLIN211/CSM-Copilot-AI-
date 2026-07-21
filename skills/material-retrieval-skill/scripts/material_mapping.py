"""Scenario mapping rules for CSM material retrieval."""

from __future__ import annotations

SCENARIO_MAPPINGS: dict[str, dict[str, object]] = {
    "启动会": {
        "aliases": ["启动会", "项目启动", "启动期", "培训"],
        "keywords": ["启动会", "项目启动", "启动期", "培训", "财务自动化", "角色分工"],
        "preferred_material_groups": ["启动会模板", "客户角色分工表", "首场景确认表&推进表"],
        "preferred_material_types": ["PPT/演示文稿", "表格/表单模板"],
        "applicable_stage": "启动期",
    },
    "角色分工": {
        "aliases": ["角色分工", "项目组织搭建", "客户协同"],
        "keywords": ["角色分工", "业务负责人", "IT负责人", "开发者", "验收人", "项目组织"],
        "preferred_material_groups": ["客户角色分工表", "首场景确认表&推进表"],
        "preferred_material_types": ["表格/表单模板", "方法论/指南"],
        "applicable_stage": "启动期",
    },
    "首场景推进": {
        "aliases": ["首场景", "首场景确认", "首场景推进", "场景确认"],
        "keywords": ["首场景", "需求确认", "场景确认", "流程梳理", "需求收集", "需求池", "上线验收"],
        "preferred_material_groups": ["首场景确认表&推进表", "速赢包/7天跑赢计划", "行业地图"],
        "preferred_material_types": ["表格/表单模板", "案例库/行业方案", "资料链接"],
        "applicable_stage": "启动期",
    },
    "需求收集": {
        "aliases": ["需求收集", "需求管理", "需求池", "需求重建"],
        "keywords": ["需求收集", "需求管理", "需求池", "需求填报", "需求说明书", "流程手册"],
        "preferred_material_groups": ["首场景确认表&推进表"],
        "preferred_material_types": ["表格/表单模板"],
        "applicable_stage": "启动期",
    },
    "低活跃促活": {
        "aliases": ["低活跃", "低活跃促活", "客户唤醒", "启动缓慢", "长期未用"],
        "keywords": ["低活跃", "未启动", "推进慢", "无首场景", "客户不动", "业务方不配合", "场景启发"],
        "preferred_material_groups": ["低活跃客户唤醒话术（标杆/场景）", "速赢包/7天跑赢计划", "千行百业用影刀", "行业地图"],
        "preferred_material_names": ["服务方法论-风险客户促活", "影刀国内电商-速赢包", "影刀跨境电商-速赢包", "千行百业用影刀 栏目", "官方 · 企业解决方案", "RPA项目推进指南"],
        "preferred_material_types": ["案例库/行业方案", "资料链接", "表格/表单模板"],
        "applicable_stage": "启动期",
    },
    "年度复盘": {
        "aliases": ["年度复盘", "QBR", "高层汇报", "项目Review", "使用总结"],
        "keywords": ["年度复盘", "QBR", "项目Review", "高层汇报", "续费价值证明", "ROI", "使用总结", "客户价值"],
        "preferred_material_groups": ["年度复盘总结模板", "项目复盘模板（月度/半年度）"],
        "preferred_material_types": ["复盘/报告材料", "PPT/演示文稿"],
        "applicable_stage": "续费期",
    },
    "QBR": {
        "aliases": ["QBR", "季度复盘", "项目Review", "高层复盘"],
        "keywords": ["年度复盘", "QBR", "项目Review", "高层汇报", "续费价值证明", "ROI", "使用总结", "客户价值"],
        "preferred_material_groups": ["年度复盘总结模板", "项目复盘模板（月度/半年度）"],
        "preferred_material_types": ["复盘/报告材料", "PPT/演示文稿"],
        "applicable_stage": "续费期",
    },
    "高层汇报": {
        "aliases": ["高层汇报", "高层复盘", "管理层汇报"],
        "keywords": ["高层汇报", "高层复盘", "年度复盘", "QBR", "客户价值", "ROI"],
        "preferred_material_groups": ["年度复盘总结模板"],
        "preferred_material_types": ["复盘/报告材料", "PPT/演示文稿"],
        "applicable_stage": "续费期",
    },
    "续费报价": {
        "aliases": ["续费报价", "报价推进", "商务推进", "商务方案", "合同"],
        "keywords": ["报价", "续费报价", "商务方案", "年框协议", "增购订单", "合同", "续约"],
        "preferred_material_groups": ["影刀报价单"],
        "preferred_material_types": ["报价单/表格模板"],
        "applicable_stage": "续费期",
    },
    "增购挖掘": {
        "aliases": ["增购", "增购挖掘", "场景扩展", "扩容", "扩展"],
        "keywords": ["增购", "扩容", "更多场景", "场景拓展", "RPA&AI", "单场景案例", "减购转增购"],
        "preferred_material_groups": ["单场景案例库", "千行百业用影刀", "行业地图", "心得&方法论", "影刀报价单"],
        "preferred_material_types": ["案例库/行业方案", "报价单/表格模板"],
        "applicable_stage": "续费期",
    },
    "降价应对": {
        "aliases": ["降价", "降价应对", "压价", "预算不足", "续费异议"],
        "keywords": ["降价", "压价", "预算不足", "减购", "只续一个账号", "续费异议", "商务谈判"],
        "preferred_material_groups": ["心得&方法论"],
        "preferred_material_types": ["案例库/行业方案", "方法论/指南"],
        "applicable_stage": "续费期",
    },
    "减购风险": {
        "aliases": ["减购", "减购风险", "只续一个账号"],
        "keywords": ["减购", "只续一个账号", "预算不足", "减购转增购", "续费异议"],
        "preferred_material_groups": ["心得&方法论"],
        "preferred_material_types": ["案例库/行业方案", "方法论/指南"],
        "applicable_stage": "续费期",
    },
    "竞品挽回": {
        "aliases": ["竞品", "竞品挽回", "被替换", "替换风险"],
        "keywords": ["竞品", "八爪鱼", "替换", "迁移", "免费实施", "竞品介入", "客户挽回"],
        "preferred_material_groups": ["心得&方法论"],
        "preferred_material_types": ["案例库/行业方案"],
        "applicable_stage": "续费期",
    },
    "长期未使用": {
        "aliases": ["长期未使用", "长期未用", "低活跃续费", "不想续费"],
        "keywords": ["长期未用", "低活跃", "没服务感", "没有价值感", "不想续费", "老客户风险"],
        "preferred_material_groups": ["心得&方法论", "低活跃客户唤醒话术（标杆/场景）"],
        "preferred_material_types": ["案例库/行业方案", "方法论/指南"],
        "applicable_stage": "续费期",
    },
    "转接客户": {
        "aliases": ["转接客户", "半路接手", "客情断层", "临期续费"],
        "keywords": ["转接客户", "半路接手", "客情断层", "临期续费", "风险客户", "快速升温"],
        "preferred_material_groups": ["心得&方法论", "项目复盘模板（月度/半年度）"],
        "preferred_material_types": ["案例库/行业方案", "方法论/指南", "复盘/报告材料"],
        "applicable_stage": "续费期",
    },
    "异常治理": {
        "aliases": ["异常治理", "稳定性优化", "异常应用", "生产力报告"],
        "keywords": ["异常应用", "失败率", "稳定性", "正常结束率", "运维", "开发规范", "生产力报告"],
        "preferred_material_groups": ["异常应用列表（取数）", "规范化运维指南(林夕)", "项目复盘模板（月度/半年度）"],
        "preferred_material_types": ["表格/表单模板", "方法论/指南", "复盘/报告材料"],
        "applicable_stage": "全周期",
    },
    "运维规范": {
        "aliases": ["运维规范", "规范化运维", "开发规范", "企业开发团队"],
        "keywords": ["运维", "规范化运维指南", "开发规范", "企业开发团队", "IT", "治理"],
        "preferred_material_groups": ["规范化运维指南(林夕)"],
        "preferred_material_types": ["方法论/指南"],
        "applicable_stage": "全周期",
    },
}

STARTUP_STAGE_KEYWORDS = ("启动会", "首场景", "需求收集", "角色分工", "启动", "低活跃促活", "客户唤醒")
RENEWAL_STAGE_KEYWORDS = ("续费", "年度复盘", "QBR", "报价", "降价", "竞品", "增购", "减购", "ROI", "高层汇报")

PRIORITY_SCORE = {"高": 10, "中": 6, "低": 3}
