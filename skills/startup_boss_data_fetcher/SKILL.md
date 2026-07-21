---
name: startup-boss-data-fetcher
displayName: 启动期 BOSS 数据抓取 Skill
description: 当需要为 RPA 启动期客户分析从 BOSS 拉取客户基础信息、账号使用、运行、应用、机器人资源和客户旅程数据并整理为标准 JSON 时使用。
---

# 启动期 BOSS 数据抓取 Skill

## 概述

本 Skill 面向 RPA 启动期 CSM Copilot Agent，负责调用 BOSS 接口拉取启动期客户分析所需数据，完成字段标准化、基础清洗、基础派生指标计算和数据质量标记，并输出统一 JSON。

## 何时使用

在以下情况使用本技能：

- 用户要求按组织 UUID、组织名称或客户简称获取启动期客户的 BOSS 数据。
- 后续启动期健康度评分、服务动作推荐或客户分析流程需要标准化输入。

不要在以下情况使用：

- 需要判断客户健康、风险、停滞或启动成功。
- 需要生成服务建议、客户报告或对客材料。

## 工作流

1. 按 `organization_uuid > organization_name > customer_short_name` 解析客户标识；缺失时返回 `MISSING_CUSTOMER_IDENTIFIER`。
2. 读取 BOSS 环境变量，初始化可配置端点的 BOSS API Client。
3. 先调用客户基础信息模块；该模块失败时返回结构化错误。
4. 分别调用账号使用、RPA 运行、应用资产、机器人资源调度和客户旅程模块；非核心模块失败时按部分成功返回。
5. 对日期、金额、时长、数量与文本字段做标准化。
6. 计算基础派生指标，只计算不做好坏判断。
7. 校验必填字段、可选字段和异常字段，并输出标准 JSON。

## 资源

- 代码入口：`fetcher.py` 中的 `fetch_startup_boss_data(...)`。
- 配置：`config.py` 中的 `BOSS_API_ENDPOINTS` 与环境变量读取逻辑。
- 测试：`tests/` 目录下的 mock 单元测试。
