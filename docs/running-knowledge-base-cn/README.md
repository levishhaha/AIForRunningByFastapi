# 跑步知识库

一个关于中长跑的循证知识库，以 **[running.wiki](https://running.wiki)** 为网站发布。它采用 [Open Knowledge Format](https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing)（OKF）wiki 构建：一个 markdown 文件目录，一个概念一个文件，彼此交叉链接成图，遵循 [LLM-wiki 模式](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)。

这一偏向是刻意的：着重于对多数跑者真正有效的方法，淡化边际收益与营销话术。每一条经验性论断都按证据质量分级，并在提出处注明来源。

## 如何阅读

从 [running.wiki](https://running.wiki) 开始，或在仓库中从 [index.md](index.md)（完整目录）开始；也可以直接跳到[基础篇](concepts/the-basics.md)，看真正重要之事的精简版。导航可使用各目录的索引文件。

知识按类型组织：

- [concepts/](concepts/index.md)——生理学与理论（VO₂max、乳酸阈、跑步经济性、耐久度）
- [techniques/](techniques/index.md)——训练与实践（跑量、间歇、减量、各大训练哲学）
- [nutrition/](nutrition/index.md)——食物、补剂与辅助手段，诚实分级
- [gear/](gear/index.md)——超级跑鞋、泡棉、碳板，以及如何读懂 GPS 手表指标
- [recovery/](recovery/index.md)——睡眠、过度训练、恢复手段、监控
- [entities/](entities/index.md)——这些方法背后的教练与科学家
- [sources/](sources/index.md)——每条论断的出处锚点

## 证据分级

每个承载论断的页面在 frontmatter 中带有 `evidence:` 字段：

| 等级 | 含义 |
| --- | --- |
| `strong` | 多项 RCT、荟萃分析或共识声明结果一致；可据以行动 |
| `moderate` | 有数项研究支持，但附带限制条件 |
| `limited` | 证据单薄、初步或结果不一 |
| `weak` | 缺乏可信支持；营销超出了证据范围 |
| `contested` | 文献中存在真实分歧 |

证据不足的主题也会有专门页面，让读者找到对其*为何*证据不足的诚实说明并附醒目警示，而不是任由营销摆布。当精英选手在文献之前采用某种做法（碳酸氢钠是常举的例子）时，这种采用会被记为值得权衡的信号，而非证据。

## 约定与维护

schema、类型词汇与编辑规范见 [CONTRIBUTING.md](CONTRIBUTING.md)。本知识库使用 `okf-wiki` skill 维护；所有文字均在 `clear-writing` skill 下撰写。[log.md](log.md) 记录变更历史。

要添加或修正内容，见 [CONTRIBUTING.md](CONTRIBUTING.md)。简言之：保持非商业、无联盟链接、无品牌推广、每条论断都要有来源；论断越离奇，来源就要越扎实。

这是个人知识库，不构成医疗或教练建议。不同的人对训练和产品的反应不同；即使证据充分的论断，也应视为需要在自己身上验证的起点。
