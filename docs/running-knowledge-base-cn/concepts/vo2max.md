---
type: Concept
title: VO₂max
description: 有氧能量产出的天花板、它能预测什么、如何用实验室、场地和可穿戴方法测量，以及每个数字该信到什么程度。
tags: [physiology]
evidence: strong
timestamp: 2026-06-24
---

# VO₂max

> [!success] 证据等级：strong
> 耐力运动表现的真实决定因素，但经常被过度宣称，而且它的可信度只等于测量它的方法。

VO₂max 是身体在运动至力竭过程中摄取和利用氧气的最大速率。它设定了有氧 ATP 产出的天花板，是中长跑成绩三大经典生理决定因素之一，另外两个是[乳酸阈值](lactate-threshold.md)和[跑步经济性](running-economy.md)（[Joyner & Coyle 2008](../sources/joyner-coyle-2008.md)；[Bassett & Howley 2000](../sources/bassett-howley-2000.md)）。

它是三者中被过度宣称最多的一个。在能力水平参差、数值范围很宽的群体中，VO₂max 与成绩高度相关；但在能力相近的一群人中，它区分跑者的能力就垮掉了，因为他们的数值聚集在一起（[Farrell et al. 1979](../sources/farrell-1979.md)；[Joyner & Coyle 2008](../sources/joyner-coyle-2008.md)）。在有训练的跑者中，乳酸阈值速度和跑步经济性的区分力更强。

## 是潜力，不是成绩

> [!warning] 高 VO₂max 是天花板，不是结果
> 庞大的有氧引擎决定了你训练之后*能*跑多快。它本身不会让你变快，一个 VO₂max 很高但没有训练的人并不能随随便便跑出好成绩。

VO₂max 描述的是身体能用多少氧气，而不是把这转化成比赛配速的能力。实现它取决于其他决定因素，那些是靠训练建立的，在未训练者身上几乎不存在：[跑步经济性](running-economy.md)、[乳酸阈值](lactate-threshold.md)处能维持的 VO₂max 比例、全程的[耐用性](durability.md)、配速判断，以及项目特有的神经肌肉技能。一个天生 VO₂max 高但没练过的人会跑得很浪费，无法维持天花板的高比例，后半段严重掉速，因为这些能力是练出来的，不是天生给的。

这就是为什么 VO₂max 几乎无法区分[有训练的跑者](individual-variation.md)——他们的数值聚集而成绩并不聚集——也是为什么[综合模型](running-economy.md)把 VO₂max 与其他决定因素*相乘*，而不是单独看待它。一个 VO₂max 平平的有训练跑者，通常能击败一个 VO₂max 很高但未训练的人。VO₂max 设定天花板，但它不产出成绩，所以一个高分数是去训练的理由，而不是训练的替代品。

## 怎么测量

这个数字的好坏只取决于产生它的方法，而这些方法的准确度相差一个数量级。

**实验室直接测量（金标准）。** 在跑台或功率自行车上做递增运动测试至力竭，呼出气由气体代谢分析仪逐口气分析，或用 Douglas 袋收集（历史参考方法）。真正的最大值由判据确认：摄氧量出现平台，按惯例是负荷增加而摄氧量上升不足约 100 ml/min，并由次要判据支持，如呼吸交换比高于约 1.10、心率接近年龄预测最大值、以及很高的主观用力程度评分（[Martín-Rincón & Calbet 2020](../sources/frontiers-2020-vo2max-testing.md)）。平台是经典的首要判据，其余为佐证，但明显的平台经常出现不了，也无法可靠复现，因此一个独立的验证阶段——再做一次力竭运动确认该值无法被超越——越来越多地被视为真正的确认，而不是平台本身。

即便这样也没有误差。用模拟器和 Douglas 袋对现代气体代谢分析仪的验证表明，设备本身的测量误差在百分之几，某款常用实验室分析仪约为 3.5%（[COSMED reassessment 2025](../sources/cosmed-2025-metabolic-cart.md)）。重复测试中生物学与技术因素合计的变异约为 5 到 6%，其中绝大部分是真实的日常生物学变异，而不是仪器误差。小于这个幅度的变化就在噪声之内。

**实验室次极量估算。** 像 Åstrand 功率自行车方案这类测试，利用心率与摄氧量之间近乎线性的关系，从固定次极量负荷下的心率反应预测 VO₂max。它们避免了令人精疲力竭的最大用力，适合年长者或临床人群，但代价是准确度：与真实值的相关系数约为 0.85 到 0.90，估计标准误约为 5 到 6 ml/kg/min（[Åstrand 诺模图效度](../sources/macsween-2001-astrand-nomogram.md)）。它们还假设一个标准的最大心率，而最大心率本身在人与人之间有约 ±10 次/分的差异。

**场地测试。** Cooper 12 分钟跑和 Rockport 1 英里走从跑出的距离、或步行时间与心率来估算 VO₂max。它们便宜且不需要设备，但估算值与实测值有显著差异，并且依赖配速技巧以及建立公式所依据的人群（[Cooper 测试效度](../sources/cooper-test-validity-2015.md)）。适合跟踪自己的变化趋势，不适合给出绝对数字。

**可穿戴设备估算。** Garmin 等厂商使用 FirstBeat 算法，从心率与跑步速度的关系推导 VO₂max：心率更低而跑得更快意味着体能更高（[FirstBeat VO₂max 白皮书](../sources/firstbeat-vo2max.md)）。厂商声称平均误差约 5%。独立验证的结果没那么好看：总体误差约 7 到 8%，在中等训练程度的跑者中尚有效，但在高度训练者中表现不佳且系统性地*低估*——在他们身上心率与配速的关系变平了（[Engel et al. 2025](../sources/engel-2025-vo2max.md)；[Železnik Mežan 2025](../sources/zeleznik-2025-vo2max.md)）。这类设备在体能低时倾向于高估，在体能高时倾向于低估。胸带能显著改善相对于腕式光学心率的估算，因为输入的好坏只取决于心率信号本身；参见[心率监测器](../gear/heart-rate-monitors.md)。

| 方法 | 典型误差 | 最适合 |
| --- | --- | --- |
| 实验室气体代谢仪，最大测试 | ~3.5% 设备误差，~5-6% 重复测试 | 参考数值 |
| 实验室次极量估算 | SEE ~5-6 ml/kg/min | 临床与未训练人群 |
| 场地测试（Cooper、Rockport） | 大，且因人群而异 | 便宜的自我跟踪 |
| 可穿戴（FirstBeat） | 厂商称 ~5%，独立验证 ~7-8%，精英中更差 | 跟踪自己的趋势 |

实际的教训与[可穿戴指标](../gear/gps-watches-and-metrics.md)之争一脉相承：把任何估算都当作你自己随时间变化的趋势来读，而不是精确的绝对值或与他人比较的依据。可穿戴设备上的 VO₂max 数月间缓慢上升是有信息量的；具体数字本身没有。

## 可训练性及其极限

在久坐成年人中，20 周标准化耐力训练使 HERITAGE 家族研究中的 VO₂max 平均提高约 17%（[Bouchard et al., HERITAGE](../sources/heritage-family-study.md)）。在已有训练的运动员身上，收益趋近于零，因为他们已接近自己的天花板。

对相同训练的反应在人与人之间差异巨大。HERITAGE 记录到同一计划下的个体变化从约 −5% 到 +48%；然而，随后一项涵盖 24 项随机对照试验的荟萃分析发现，其中大部分变异可归因于测量误差，而不是可训练性上真正的生物学差异（[Renwick et al. 2024](../sources/renwick-2024-vo2max-trainability.md)），这为 HERITAGE 的发现（[Bouchard et al., HERITAGE](../sources/heritage-family-study.md)）加上了限定。可训练性变异中多达一半是可遗传的，尽管那个约 47% 的数字是最大估计值，给出的是上限而非精确份额。这是支持跑者训练方式应[个体化](individual-variation.md)的最清晰的单一论据。提升 VO₂max 最有效的是接近天花板的高强度训练，这正是[间歇训练](../techniques/interval-training.md)的依据，不过跑量能构建支持性的外周适应；一项大型元回归发现，累计训练负荷——跑量乘以强度——是 VO₂max 增益的最佳单一预测因子（[Mølmen et al. 2025](../sources/molmen-2025-mitochondrial-capillary.md)）。

## 典型数值

精英男性中长跑运动员的 VO₂max 约在 70 到 85 ml/kg/min，马拉松大约以 VO₂max 的 75 到 85% 强度跑（[Joyner & Coyle 2008](../sources/joyner-coyle-2008.md)）。有记录的最高值属于越野滑雪和自行车运动员而非跑者，反映了那些项目更大的活跃肌肉量。高于约 90 ml/kg/min 的具体纪录数字多半是轶事，应如此看待。

## 相关页面

- [乳酸阈值](lactate-threshold.md)
- [跑步经济性](running-economy.md)
- [乳酸测试](lactate-testing.md)
- [个体差异与可训练性](individual-variation.md)
- [间歇训练](../techniques/interval-training.md)
- [GPS 手表与数据指标](../gear/gps-watches-and-metrics.md)
- [心率监测器](../gear/heart-rate-monitors.md)
