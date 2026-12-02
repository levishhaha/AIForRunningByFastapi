# 跑步知识库——维护说明

本仓库是一个关于中长跑的 Open Knowledge Format（OKF v0.1）wiki 知识包，以 [running.wiki](https://running.wiki) 为网站发布。它遵循 LLM-wiki 模式：一个 markdown 文件目录，一个概念一个文件，文件路径即概念的身份，包含 YAML frontmatter 和 markdown 正文。文件之间的交叉链接构成图。

本文件是维护该知识包的操作说明。编辑规则——立场、页面类型、证据等级、callout 映射与文风规范——在 [CONTRIBUTING.md](CONTRIBUTING.md) 中，以其为准。撰写或编辑任何页面前先读它。本知识包使用 `okf-wiki` skill 维护；所有文字均在 `clear-writing` skill 下撰写。

## 目录结构

```text
/
├── index.md            # 网站首页与目录，从这里开始导航
├── log.md              # 收录与编辑的只追加历史
├── CLAUDE.md           # 本文件——维护说明
├── CONTRIBUTING.md     # schema、证据等级与文风规范（权威）
├── README.md           # GitHub 门面
├── sources/            # 来源页（出处锚点）
├── concepts/           # 概念页（生理学、理论）
├── techniques/         # 技法页（训练、实践）
├── nutrition/          # 物质页（食物、补剂、辅助手段）
├── gear/               # 装备页
├── recovery/           # 恢复与休息页（技法与概念）
├── injury/             # 伤病与肌肉骨骼健康页（技法与概念）
└── entities/           # 实体页（教练、科学家、机构）
```

每个子目录都有自己的 `index.md`。恢复与休息类材料归到 `recovery/` 之下以便导航，尽管单个页面的类型是 `Technique` 或 `Concept`；伤病与肌肉骨骼健康类材料以同样理由归到 `injury/` 之下。

## 维护

三种操作，全部通过 `okf-wiki` skill 完成：收录来源、查询编译后的 wiki、健康度 lint。模型提出方案；由人在写入前批准。新增或移动页面的改动，也要更新相关的 `index.md` 文件，并向 `log.md` 追加一条带日期的记录。
