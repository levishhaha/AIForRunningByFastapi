# 日志

收录与编辑的只追加历史。每条记录对应一个事件，最新的排在底部。

## [2026-06-24] init | 知识包初始化

创建了关于跑步的 OKF wiki 知识包：schema（`CLAUDE.md`）、README、主索引，以及按类型划分的子目录结构（`sources/`、`concepts/`、`techniques/`、`nutrition/`、`gear/`、`metrics/`）。在生理、训练、营养、装备与恢复领域铺下第一批带证据分级的页面。

## [2026-06-24] ingest | Marius Bakken 谈 Norwegian Method（Science of Running, 2026）

为 Science of Running 的访谈新增来源页，并新建 Concept 页面 `concepts/muscle-tone.md`（evidence: weak），内容是 Bakken 的“muscle tone”框架及其与耐久度的关系。已从 `concepts/durability.md` 和 `techniques/double-threshold.md` 交叉链接过去。

## [2026-06-24] seed | 首轮内容建设

从四轮循证调研（生理与训练；超级跑鞋与泡棉；营养与辅助手段；休息与恢复）加上两次后续调研（可穿戴指标的准确性与 Canova 方法；更广的训练哲学图景）播种了整个知识包。撰写了 7 篇 concept 页面、12 篇 technique 页面、14 篇 nutrition 页面、6 篇 gear 页面、8 篇 recovery 页面、7 篇 entity 页面，以及一个 `the-basics` 落地页，全部带证据分级并引用了 152 个来源页。新增 `entities/` 目录，并更新 schema 以记录真实结构（`recovery/`、`entities/`；`Metric` 类型保留待用）。应用户要求加入 `the-basics` 以突出那 95% 的内容，并添加了包括 Iglói 在内的人物页。

## [2026-06-24] expand | 加深内容与新增页面

开始把页面从单薄的摘要加深，以 `concepts/vo2max.md` 作为深度样板（新增测量方法、方法对比表、测试准确性，以及实验室测试与 FirstBeat/可穿戴估算的对比）。新增两个页面：`gear/heart-rate-monitors.md`（按传感器类型划分的准确性）和 `concepts/lactate-testing.md`（实验室与指尖采血测试）。扩充了 `nutrition/hydration-and-electrolytes.md`（膳食盐是否充足、以及补充剂在什么情况下才真正有必要）、`nutrition/creatine.md`（力量训练方面的论证）、`gear/carbon-plate.md`（碳板对泡棉施加负荷的作用）、`gear/gps-watches-and-metrics.md`（“读说明书”使用章节）以及 `techniques/polarised-training.md`（关于“Zone 2”命名冲突的警示）。新增七个来源页。

## [2026-06-24] expand | 生理学板块加深

把生理学板块提升到 `concepts/vo2max.md` 确立的深度标准：重写了 `lactate-threshold.md`（乳酸是什么、相互竞争的阈值定义、训练、%VO₂max 的细节）、`running-economy.md`（能量消耗与氧耗、测量与变异、决定因素、什么能改善它）和 `durability.md`（用前后测与解耦来评估、什么能训练它）。为跑步经济性与耐久度的测量新增来源页。

## [2026-06-24] style | Quartz callout 全面整理

在全部 56 个承载论断的页面（concepts、techniques、nutrition、gear、recovery、entities）的 H1 下方新增标准证据 callout，由 `evidence:` 等级映射而来：strong → success，moderate → info，limited/cautionary → warning，weak → danger，contested → question；没有等级的 entity 使用 info 的“Coach/Scientist”横幅。采用 Obsidian/Quartz 的 callout 语法，使知识包通过 Quartz 发布时能干净渲染。极化训练、抗氧化与冷水浸泡的横幅在页面主旨需要时使用 cautionary 类型。

## [2026-06-24] expand | 潜力与成绩的框架，以及更广的 callout

在 `concepts/vo2max.md` 中加入“高 VO₂max 是上限而非成绩”的区分（引擎再好也要训练才能变成成绩），并把同样的“必要但不充分”框架作为 callout 应用到 `running-economy.md`、`gear/super-shoes.md` 和 `techniques/strength-training-for-runners.md`。把 callout 拓宽到证据横幅之外：在训练、营养、装备和恢复各板块加入 tip、example 和 warning callout（实操安排、算例、常见错误、剂量、决策规则）。

## [2026-06-24] expand | 训练、营养、装备、恢复板块加深

带着实操应用章节，把其余板块拉向生理学的深度标准：间歇课与常见错误；长距离跑、打基础、热适应与双阈值的做法；周期化的默认方案与一个减量算例；跑量与强度的应用；Canova 训练课示例；马拉松补给、碳水填充与咖啡因算例；碳酸氢盐、铁与硝酸盐的实操警示；每日蛋白质目标；轮换跑鞋；睡眠卫生；冷水浸泡决策规则；过度训练的预警信号。

## [2026-06-24] add | 新页面、伤病预防与手工索引

新增 `techniques/fartlek.md`、`techniques/workout-types.md`（跑法类型地图）和 `concepts/running-for-beginners.md`。在 `strength-training-for-runners.md` 中加入伤病预防章节，引用 Lauersen 2018 荟萃分析（力量训练可把过劳伤风险大致减半），并新增相应来源页。继续加深营养板块：`beta-alanine.md` 完整的做法与结论章节、`antioxidant-supplements.md` 的“食物优先”与例外章节。把新页面接入 concepts、techniques 与主索引。由于命令行分类器不可用，手工重新生成了 `sources/index.md`，以收录本次会话新增的来源页。

## [2026-06-24] add | 恢复器械、拉伸、适应与进阶指南

新增 `recovery/stretching.md`（拉伸不能预防过劳伤；柔韧性更高并不更好）、`recovery/foam-rolling.md`、`recovery/massage-guns.md` 和 `recovery/compression-boots.md`（诚实地评为以主观感知为主）。新增 `concepts/physiological-adaptations.md`，讲组织适应时间线（心血管快、肌肉数周至数月、肌腱与骨骼数月）以及为何这种错配导致“too much too soon”（量大来得太快）伤病，另有 `concepts/running-for-intermediates.md`。根据用户反馈，把 `recovery/sleep.md` 和 `techniques/base-building.md` 从 moderate 重新评为 strong，因为睡眠与稳定有氧基础的重要性证据充分，即使子论断（延长幅度、最佳跑量）不那么确定。新增六个来源页，并手工把一切接入各索引。

## [2026-06-24] style | 移除自我指涉与比喻毛病

从内容页面移除自我指涉的元叙述（如“run through this wiki”、“this page exists to”、“kept here”、“centre of gravity”、“this page records”之类措辞），这些被标记为违反 clear-writing 文风规范，逐条改写为承载实际内容。修正比喻毛病（“it bites”、“rewards patience and punishes haste”）以及被禁用的“not X, it is Y”句式。CLAUDE.md 和 README 合理地描述本知识包，予以保留。

## [2026-06-24] grade | 跑量与强度重新分级

在睡眠与打基础的重新分级之后，复查了所有证据等级，把 `techniques/training-volume-vs-intensity.md` 从 moderate 更正为 strong，因为它的核心论断（跑量驱动成绩）与打基础是同一条证据充分的论断。其余 moderate 在标题层面保持为真正的 moderate。

## [2026-06-24] add | 跑鞋、赤足、增强式训练与按摩

新增 `gear/running-shoes.md`（舒适与轮换优先于内翻与足弓模型）、`gear/barefoot-running.md`（改变力学机制，无已证实的伤病或成绩收益）、`techniques/plyometrics.md`（弹性能量回馈提升经济性）和 `recovery/massage.md`（手法按摩与运动按摩，多为主观感知）。新增三个来源页，并手工接入各索引。

## [2026-06-24] add | 肌肉/心血管/呼吸生理，以及证据更正

新增三篇关于训练适应的生理页面：`concepts/energy-systems.md`、`concepts/muscular-adaptations.md`（线粒体、毛细血管化、氧化酶、脂肪氧化）和 `concepts/cardiovascular-and-respiratory-adaptations.md`（心脏与血液驱动 VO₂max；肺很少限制健康跑者）。更正 `cold-water-immersion.md` 和 `recovery-modalities.md`：CWI 明显削弱力量/增肌适应，但耐力适应的证据不明，所以常见的“冰浴破坏跑步适应”说法被夸大了；CWI 在手段排名中降级。扩充 `lactate-testing.md` 的方向性与日常混杂因素（饮食、高温、疲劳、咖啡因、采样）。在 `massage.md` 加入触发点章节（“结节”模型验证不佳；局部按压仍能带来急性缓解）。把“跑量促成”的论点织入 `barefoot-running.md` 和 `running-shoes.md`：进步来自练得更多，所以能减少伤病、让跑量成为可能的工具净收益为正，而赤足跑通不过这一检验。新增六个来源页。

## [2026-06-24] add | 糖原页面；硝酸盐资金来源审视

新增 `concepts/glycogen.md`（储存、耗尽与“撞墙”、填充、赛中补给、通过训练节省、train-low）。重做 `nutrition/dietary-nitrate.md`，去掉夸大的“well researched”框架，加入“研究质量与谁在资助”章节：硝酸盐研究很多，但样本小、年轻、业余、男性，效应温和且有条件，成绩文献集中在 University of Exeter 团队，该团队与 Beet It（James White Drinks，标准研究用饮品的生产商）有公开承认的商业关系。新增两个来源页（umbrella review；Exeter–Beet It 关联）。把糖原接入各索引与碳水化合物页面。

## [2026-06-24] add | Nomio、补剂审视框架、紧绷与力量的关联

新增 `nutrition/nomio-broccoli-shots.md`（西兰花芽硫氰酸酯饮品：NRF2 机制看似合理，精英圈大力炒作，无已发表的成绩证据；与硝酸盐相同的 Karolinska/GIH 通向商业的模式）和 `nutrition/evaluating-supplements.md`，一个对每条补剂声称应用一致审视的框架页（谁资助、研究质量、生物标志物 vs 成绩、精英采用作为弱信号、污染），并从补剂枢纽页链接。在 `massage.md` 加入“紧绷即信息”章节，把慢性紧绷与可能的薄弱环节、以及力量训练优于反复按摩的论证联系起来。新增两个来源页。

## [2026-06-24] lint | 全面健康检查

对 266 个文件（181 个来源、75 个内容页）运行完整的 OKF lint 清单。内部断链为零；frontmatter 全部合规（每个页面都有有效 `type`，每个论断页都有 `evidence` 等级，时间戳均为 ISO）；孤立页面为零；每个来源页至少被一个内容页引用；所有目录索引完整、主索引链接全部可解析。修复了唯一的发现——四个只能通过索引到达的页面——方式是加入文字交叉链接：polarised-training 链到 `stephen-seiler`、canova-method 链到 `renato-canova`、strength-training 链到 `plyometrics`、running-for-beginners 链到 `running-for-intermediates`。矛盾、过时论断与重复事实经人工复查：无遗留问题。

运行了 OKF lint 清单。修复了一个缺失的来源页（`maunder-2021-durability`，被 durability 和 muscle-tone 引用），并把两个孤立来源（`san-millan-2018`、`hottenrott-2012-volume`）接入 training-philosophies 页面。结果：内部断链为零，每个页面都有 `type`，每个论断页都有 `evidence`，无孤立页面，每个来源页至少被一个内容页引用，所有目录索引完整。`CLAUDE.md` 中有一处链接是刻意的语法示例，不是导航链接。

## [2026-06-24] red-team | 论断审计与更正

对每个承载论断的页面做了一轮对抗性准确性检查，把每条关键论断与其一手文献、与其自身引用的来源逐条比对，需要为更正论断寻找新出处时进行了新的网络调研。未发现捏造的事实，也未发现不安全的剂量建议；缺陷在于过度精确的表述、把单一小型研究当作普遍规律，以及少数超出正文证据范围的等级。所做的更正：

- **删除捏造的引用。** `gear/heart-rate-monitors.md` 为胸带准确性论断引用了不存在的“Hettiarachchi et al. 2019”（该链接实际指向不相关的 Zhang 2020 光学心率荟萃分析）。替换为经过验证的锚点——新来源 `schaffarczyk-2022-polar-h10.md`（Polar H10 对照标准 ECG）。
- **热适应重写。** `lorenzo-2010-heat` 中凉爽条件下的 VO₂max/计时赛收益与控制更好的研究相矛盾；重写该页面，让稳健的论断（血浆容量扩张、体温调节、高温下的收益）承担论证，凉爽条件的迁移则标为 contested。更正 Lorenzo 来源（期刊、样本），并新增 `keiser-2015-heat`、`mikkelsen-2019-heat`、`tyler-2016-heat-meta`。
- **超级跑鞋。** 重新表述 Alda-Blanco 2025 的肌肉损伤零结果（它比较的是两款超级跑鞋，因此无法反驳超级跑鞋 vs 传统跑鞋的恢复论断），并为此前无引用的“每 100 g 约 1%”鞋重数字给出规范锚点——新来源 `hoogkamer-2016-shoe-mass.md`。
- **力量训练。** 解决内部矛盾（`strong` + “证据最充分的应用主题” vs 正文的“小型、短期试验”）：把证据充分的经济性收益与较弱的成绩迁移分开，并指出 Lauersen 的伤病数据主要来自非跑者人群。
- **等级与精确度。** 把 `recovery/sleep.md` 从 strong 改为 moderate、`recovery/compression-boots.md` 从 moderate 改为 limited（同级一致性）。弱化单一研究的精确表述：跑量（Casado r=0.75）、停训（Coyle 7%/12 天）、减量幅度，以及 HERITAGE 的遗传度（上限估计），涉及 vo2max、individual-variation、base-building 和 the-basics。
- **其他论断修正。** 耐久度现在把疲劳数值标注为 LT1（而非泛指的阈值）；Seiler 2006 的样本在 Seiler 与极化页面上正确写为 11 名青年滑雪运动员；极化“80/20 按时间而非按课次”的论断被弱化以承认两种口径；Iglói“49 项世界纪录”加了限定，记为据报告的、跨时代跨项目的合计；咖啡因的假精确“6% RPE”与“9 mg/kg 上限”已更正；肌纤维类型论断收窄为 IIX→IIA。核实了 Jack Daniels 的 1933–2025 年份（正确；保持原样）。

新增五个来源页并在 `sources/index.md` 中登记。

## [2026-06-24] add | 高原训练

新增 `techniques/altitude-training.md`（evidence: contested），填补一个显眼的空白：此前知识包没有高原页面，尽管这个主题很受关注。该页面坦诚面对文献中的分歧：EPO 到血红蛋白量的机制与约 1.1%/100 h 的剂量反应关系已确立，但训练有素跑者的平原成绩收益存在争议——一项安慰剂对照试验（Siebenmann 2012）什么也没发现，而阳性荟萃分析（Bonetti & Hopkins 2009）与怀疑派综述（Lundby & Robach 2016）持相反意见。内容涵盖三种模型（LHTL 支持最多，LHTH 与 live-low-train-high 较弱）、约 2,000–2,500 m 的居住窗口、应答者/非应答者标签不可靠，以及铁的前提条件。按本知识包的编辑立场，对几乎普遍的精英采用单独作了“有烟未必有火”的处理，作为值得权衡的信号而非证据，并明确与碳酸氢钠类比。标出了“train low”与碳水化合物语境下的命名冲突。新增八个来源页，把该页面接入 techniques 与主索引，从 heat-acclimation 交叉链接过来，并把热适应的索引条目改得与其 contested 的凉爽条件论断一致。

## [2026-06-24] expand | 覆盖缺口建设：伤病、女性运动员与另外 20 个页面

填补缺口审计暴露的两个最大空洞（伤病与健康；女性运动员）以及一长串缺失的训练、生理与生活方式主题。新增 25 个内容页与约 80 个新来源页，由五轮调研与起草完成，并通过文风与引用完整性复查。新内容：新的 `injury/` 目录（`running-injuries`、`bone-stress-injuries`、`tendinopathy`、`common-overuse-injuries`）及其索引；女性运动员与能量板块（`nutrition/red-s`、`concepts/the-female-runner`、`concepts/menstrual-cycle-and-training`、`nutrition/body-composition-and-weight`、`nutrition/disordered-eating`、`nutrition/vitamin-d-and-calcium`）；训练方法（`techniques/race-pacing`、`hill-training`、`warm-up-and-cool-down`、`distance-specific-training`、`nutrition/gut-training`）；生理与人群（`concepts/biomechanics-and-gait`、`fatigue-mechanisms`、`anaerobic-capacity-and-speed-reserve`、`masters-runners`）；以及健康与生活方式（`concepts/running-and-health`、`concepts/heat-illness`、`recovery/sauna`、`stress-and-life-load`、`travel-and-jet-lag`、`active-recovery`）。等级诚实反映证据：RED-S 与肌腱负荷康复为 strong，月经周期与跑步健康页面为 contested，桑拿与时差为 limited。

根据用户指示，在所有伤病页面、所有营养页面和医学概念页面（热病、跑步与健康）加入标准的 `Not medical advice` 警示 callout，把读者导向医生、物理治疗师或注册营养师；把该约定记入 `CLAUDE.md`，并在 schema 中登记新的 `injury/` 目录。修复了三个文件名与实际作者不符的来源 slug（重命名为 `mancine-2020-disordered-eating-prevalence`、`mountjoy-2018-ioc-reds`、`pluim-athletes-heart`）。按领域重新生成 `sources/index.md`（现有 281 个条目，新增 Injury 部分），并把每个新页面接入其子索引与主索引。对 394 个文件做最终链接检查：内部断链为零（除 CLAUDE.md 那处刻意的语法示例外），无未被引用的来源页。

## [2026-06-24] red-team | 全面内容红队、更正与 30 页覆盖建设

对每个类别（生理、训练、营养、装备、恢复、伤病、实体）做了六条战线的内容红队，外加一次横向完整性审计。知识包的结构经受住了检验：零断链、零孤立页面、无索引漂移、证据字段与医疗 callout 全覆盖。发现集中在若干准确性失误、一些超出自身正文证据的等级、一处真实的出处缺陷，以及真正的内容广度缺口。

出处与准确性更正：

- **修复张冠李戴的引用。** LEA/RED-S–骨骼的来源是捏造的“Jeukendrup et al. 2024”；真实论文是 Gallant et al. 2024（*Sports Medicine*，PMID 39485653）。把来源重命名为 `gallant-2024-lea-reds.md`，更正五处正文引用（bone-stress、red-s、disordered-eating、body-composition）与来源索引，并删除错误文件。核实了 Jack Daniels 的 1933–2025 年份（正确；卒于 2025 年 9 月 12 日）。
- **矫形器来源标错。** `bonanno-2018-orthoses.md`（PMID 28935689）其实是 Whittaker et al. 2018 关于足跟痛的论文，且带着属于 Bonanno 2017 的预防效果夸大。重命名为 `whittaker-2018-plantar-orthoses.md`，范围限定为足跟痛，并把预防论断拆分到 `bonanno-2017-orthoses-prevention.md`，分布在足跟痛、common-overuse 与 insoles 页面。
- **论断修正。** 800 米从“匀速分段”更正为约 60–65% 有氧（energy-systems）；VO₂max 平台期改写以反映其常不存在、验证阶段才是真正的确认；肌腱 ≤5/10 疼痛规则从一篇骨应力论文重新引用到其真实来源（新 `silbernagel-2007-pain-monitoring.md`）；ITB 泡沫轴论断重新锚定到 Fairclough 实际所示；高风险的第五跖骨部位更正为 Jones 区骨干；ACWR/单次课论断弱化以匹配有争议的文献；力量训练经济性范围更正为典型的 2–4%；比赛配速的变异性代价与 800 米正分段论断弱化；碳水填充的内部数字与一处错误交叉引用已修复。
- **证据等级重新校准**以匹配各页面的核心论断：the-long-run moderate→limited、running-and-health contested→strong（长寿）、sleep moderate→strong（剥夺睡眠）、barefoot-running contested→limited；durability 基于推理保持 moderate。为 menstrual-cycle-and-training 补上缺失的“Not medical advice” callout。

夯实基础（根据用户引导）：重写 `concepts/the-basics.md`，加入明确的“收益顺序”（规律性、跑量、睡眠、补给、少量高强度、最后那几个百分点），并在 14 个边缘页面（恢复小器械、被炒作或证据薄弱的补剂、虚荣指标装备）织入一致的“keep it in proportion”callout 指回该页。

覆盖建设：新增 30 个带已核实来源的内容页（每条新引用在使用前都按作者/DOI 对照 PubMed 或出版方核实）。训练：threshold-and-tempo-training、cross-training、return-to-running、strides-and-drills、training-load-management、ultra-and-trail-training。营养：daily-carbohydrate-and-energy、pre-race-fuelling、recovery-nutrition（同时回答训练中补碳水是否有助恢复）、low-carbohydrate-and-keto、carbohydrate-periodisation、collagen-and-vitamin-c、alcohol、omega-3。伤病：patellofemoral-pain、plantar-fasciopathy、achilles-tendinopathy、muscle-strains、injury-prevention、practical-niggles（把最常见的伤病从单一合并页拆出）。生理：critical-speed-and-power、fat-oxidation-and-metabolic-flexibility、thermoregulation、vo2-kinetics、pregnancy-and-postpartum-running、youth-running。装备：trail-running-shoes、insoles-and-orthotics。恢复：naps、blood-flow-restriction。为 strength-training-for-runners 加入了具体的循证提升章节。

对全部 30 个新页面做了一轮 clear-writing QA（移除破折号、元叙述与自我指涉泄漏、比喻毛病、三段式排比与美式拼写），把每个页面接入其子索引与主索引，并做了完整链接检查：除 CLAUDE.md 那处刻意的语法示例外，内部断链为零。

## [2026-06-25] ingest + lint | 跑团、教练与训练应用；全库 lint 与 clear-writing 通检

围绕训练环境新增五个内容页，每个都以已核实的来源调研（每条引用在使用前都对照 PubMed、出版方或管理机构核实）：`techniques/run-clubs.md`（社交与社群跑）、`techniques/parkrun.md`（免费的每周计时 5 公里，因其独特的研究文献而单独成页）、`techniques/athletics-clubs.md`（英国注册俱乐部、治理结构与人才培养环境文献）、`techniques/coaching.md`（教练 vs 自我训练、教练-运动员关系）和 `gear/training-apps.md`（跟踪、社交、负荷分析与自适应计划类应用）。全程的编辑方针：组织与行为层面的事实是扎实的，但因果性的成绩声称（俱乐部和教练让你更快；AI 计划已验证）薄弱或不存在，应用的负荷指标与跑步功率是模型估算而非测量值。创建 29 个新来源页，并复用 `nielsen-2014-10-percent` 与 `haugen-2022-elite`。把四个页面接入 techniques 与 gear 子索引，以及主索引中新的“The training environment”部分。

对整个知识包做 lint。结构健康度本来就好：内部断链为零（除 CLAUDE.md 那处刻意示例外）、frontmatter 问题为零、孤立页面为零、内容页被索引完整覆盖。修复了唯一的实际发现：`sources/index.md` 漂移到 337 个条目中只有 281 个，导致 56 个既有来源未列出；重新生成索引以列出全部来源（既有条目原样保留并在其领域部分内重新排序，56 个缺口加上 29 个新条目按领域补入）。其余 lint 发现较小，留待复查而非自动执行：若干建议的交叉链接（从 anaerobic-capacity-and-speed-reserve 链到 vo2-kinetics；从若干 techniques 页面链到 critical-speed 与 fat-oxidation；从 phil-maffetone 链到 vo2max）、`running-for-intermediates.md` 中一处外观上的相对路径小问题，以及 `stress-and-life-load.md` 中引用年份与 slug 不匹配（链接文字 2012 vs slug `stults-kolehmainen-2014`）。

对全部 142 个内容页做 clear-writing 通检，每个目录一个评审 agent，按 clear-writing skill 执行。文字本已合规：零美式拼写、零填充连接词、无清嗓子式开场或元叙述，破折号仅出现在许可的列表分隔与标题模式中。共应用的编辑：三处琐碎修改（`entities/mihaly-igloi.md` 的“stands as influential”改为“remains influential”；`injury/common-overuse-injuries.md` 与 `injury/practical-niggles.md` 的双引号改单引号一致性）。

## [2026-06-25] expand | 缺口填补第一波：心理、心率训练、运动内衣、植物性饮食、疾病、跑走结合

一次缺口分析发现知识库在心理维度、用力/心率指导、服饰以及若干实操主题上偏薄。第一波新增六个内容页，每个都以已核实、带引用的来源调研：`techniques/mental-training.md`（心理生物学模型与用力感知、自我对话、目标设定、注意力，并诚实注明小效应）、`techniques/heart-rate-and-effort-training.md`（最大心率误差、为何各区间模型不可比因为锚定不同、心率漂移、谈话测试与 RPE，以及为何对体能极好的人来说，随着限制因素从代谢负荷转向肌肉骨骼负荷，心率上限不再是轻松跑的约束）、`gear/sports-bras-and-apparel.md`（乳房生物力学、支撑减少位移、疼痛以及可能的氧耗、合身才是真正的问题，另有袜子与面料）、`nutrition/plant-based-running.md`（素食/纯素饮食在规划得当时是中性的，需要规划 B12、铁、omega-3 与肌酸）、`concepts/illness-and-immune-function.md`（有争议的 J 曲线与开放窗口、发热不训练的规则、睡眠与补给优先于补剂）、`techniques/run-walk-method.md`（计划性步行间歇：较慢跑者用相近成绩换来更少酸痛，较快跑者不然，伤病声称未证实）。创建 41 个新来源页；复用 `teixeira-2012-sdt-exercise`、`storoschuk-2025-zone2`、`san-millan-2018`、`nieman-1998-cho-immune` 和 `nielsen-2014-10-percent`。发现并删除一个重复来源（`tanaka-2001-hrmax` 与既有的 `tanaka-2001-maximal-heart-rate` 重复），引用已重新指向。重新生成 `sources/index.md` 并把六个页面全部接入其子索引与主索引。编辑方针全程保持：效应真实但温和，实验室到比赛与自我选择的警示放在前面，最坚定的单条规则（发热不训练）与周围有争议的理论分开。

## [2026-06-25] expand | 缺口填补第二波：音乐、寒冷天气、空气质量、跑步机、压缩、补水装备与三个条目

第二波用九个页面和 26 个新来源页填补了其余缺口分析项，全部经过调研与引用。技法：`music-and-running.md`（温和、主观感受、低于阈值的辅助；耳机安全与比赛规则）、`cold-weather-running.md`（凉爽有益而严寒有害，“肺不会冻结”的更正以及 EIB 才是真正的气道问题，冻伤与失温按风寒指数计；not-medical-advice callout）、`treadmill-running.md`（总体上与户外相当，1% 坡度规则随速度变化的真实情况、热量积聚与专项性）。概念：`air-quality-and-pollution.md`（跑步提高吸入剂量，但收益通常仍然占上风；选路线和时段胜过戴口罩；not-medical-advice callout）。装备：`compression-apparel.md`（评为 weak：无成绩收益，恢复效应小且多为主观感受，静脉回流机制缺乏支持）和 `hydration-carriers.md`（实用的款式指南，与补水证据交叉链接）。实体：`marius-bakken.md`（Norwegian 双阈值方法）、`tim-noakes.md`（中枢 governor 模型、有争议的 LCHF 倡导）、`matt-fitzgerald.md`（推广 80/20）。复用 `noakes-2012-central-governor`。重新生成 `sources/index.md`（432 个来源）并把每个页面接入其子索引与主索引。链接检查干净（只标记了 CLAUDE.md 示例）；零孤立页面、零 frontmatter 问题。研究 agent 标记的未经核实的细节（如确切的最佳温度、World Athletics 耳机条款、Bakken 的出生年份）被弱化或省略，而非断言。

## [2026-06-25] add | 贡献指南

在根目录新增 `CONTRIBUTING.md`，列出贡献的行为规范：保持非商业、无联盟链接、不推广具体品牌、每条论断在使用处给出来源，以及论断越离奇来源越要扎实。并入了既有的编辑规范（一个文件一个概念、取代而非删除、clear-writing 文风、not-medical-advice callout、同步更新关联文件）。在 README 的 Conventions and maintenance 下链接到它。

## [2026-06-25] add | 按自己的能力训练

新增 `techniques/train-for-your-ability.md`（Technique，evidence: moderate）：合适的跑量是你能承受的最大量，而不是精英能承受的最大量，照搬精英的里程与长距离跑大多只是引入伤病风险。主要基于既有来源构建（Tjelta 2016 关于精英跑量、Casado 2021 关于跑量作为驱动力、Johansen 2025 与 Nielsen 2014 关于巨大跳跃带来的伤病、HERITAGE 关于可遗传的可训练性），幸存者偏差的论点以推理方式呈现而非断言。新增一个来源页 `tucker-collins-2012-genes-training.md`（BJSM 46(8):555-561），支撑“精英成绩是与训练相互作用的基因上限，而非仅靠训练”的论断。在 individual-variation、training-volume-vs-intensity、training-load-management 和 the-basics 中加入互链，并把该页面加入 techniques 与主索引以及来源索引。

## [2026-06-25] restructure | 网站框架、schema 移至 CONTRIBUTING、running.wiki

为 running.wiki 公开网站重组了元文件。(1) 把 schema 与文风规范移出 AI 指令文件：`CLAUDE.md` 现在是一份简短的维护说明（定位、目录结构、okf-wiki 工作流），指明 `CONTRIBUTING.md` 是编辑立场、页面类型词汇、证据等级、callout 图标映射与写作约定的权威所在，并要求助手编辑前先读它。`CONTRIBUTING.md` 吸收了全部这些内容，成为面向人的唯一页写法指南；其原先“先读 CLAUDE.md”的指引被反转。(2) 为会把索引当作网页而非仓库脚手架的读者重新框定索引：从 `index.md` 中去掉“the master catalogue”和 `CLAUDE.md` 的 schema 链接（现指向贡献指南），并把 `sources/index.md` 从“provenance anchors for every claim in the wiki”改写为平实的读者文字。(3) 在 `README.md`（开头部分与“how to read it”章节）加入网站地址，并把其 schema 引用从 `CLAUDE.md` 改指 `CONTRIBUTING.md`。没有内容页改动；`log.md` 的历史按原样保留其对 `CLAUDE.md` 的原有提法。

## [2026-06-25] style | callout 审计：证据横幅严格映射到等级

对照受支持的 Quartz callout 类型审计了全部 142 个内容页的 callout 使用。结构是健全的——在用的每种 callout 类型都是合法的 Quartz，`Not medical advice` 提示与 `Keep it in proportion` 提示应用一致，正文 callout（tip/example/warning/note）各有用途。唯一的系统性不一致是证据横幅：原约定（2026-06-24 记录）映射“limited/cautionary → warning”，但实践中多数 `limited` 和 `moderate` 页面用 `info`，而有十一个页面用 `[!warning]` 来评论风险或过度营销，于是横幅颜色在多数页面表示等级、在少数页面表示态度。把横幅规范化为严格映射等级——`strong → success`、`moderate → info`、`limited → info`、`weak → danger`、`contested → question`——并把警示移入正文；这十一个页面中有九个的正文本来就另带 `[!warning]`/`[!tip]`；没有的两个（barefoot-running、deload-and-rest）其警示句本就写在横幅文字内。更换图标的页面：heat-illness、cold-water-immersion、disordered-eating、body-composition-and-weight、antioxidant-supplements、barefoot-running、double-threshold、canova-method、periodisation、deload-and-rest（warning→info）和 stretching（warning→question）。修复三处一次性失误：`gear/compression-apparel.md`（weak 却用了 `info` → `danger`）、`techniques/workout-types.md`（开头是 `[!info] Overview` 而非证据横幅；现为 `[!info] Evidence: moderate`）和 `entities/phil-maffetone.md`（唯一带证据横幅和 `evidence:` frontmatter 字段的实体，而 schema 把该字段保留给承载论断的类型；转换为标准的实体 `[!info]` 角色横幅，weak 评级保留在正文中，并删除多余的 frontmatter 字段）。把固定的等级→图标映射记入 `CLAUDE.md` 以免再次漂移，取代早先的 cautionary 横幅约定。

## [2026-06-25] add | 乳酸穿梭

把乳酸穿梭提升为独立页面（`concepts/lactate-shuttle.md`，Concept，evidence: strong）。该概念此前分散在 `lactate-threshold.md` 和 `energy-systems.md`（两者都引用 `san-millan-2018`）中，没有自己的家。页面涵盖细胞间与细胞内穿梭、携带乳酸且密度可训练的 MCT 转运体，以及乳酸作为燃料、糖异生前体和信号的三重角色，并对血乳酸作“strain not stress”的重新表述。锚定于新来源页 `sources/brooks-2018-lactate-shuttle.md`（George Brooks，*Cell Metabolism* 27(4):757-785，2018，乳酸穿梭理论的经典陈述；eScholarship 上有开放获取版本）。接入互链：`lactate-threshold.md` 中“lactate-shuttle transporters”的提法、`energy-systems.md` 中“fuel the body reuses”的提法、`muscular-adaptations.md` 中“clears lactate”的提法现都指向新页面，该页面也列在各页的 Related 部分。已加入 concepts 与来源索引。

## [2026-06-25] add | DOMS、运动诱发性支气管收缩、训练强度区间

填补覆盖审计暴露的三个缺口。(1) `recovery/delayed-onset-muscle-soreness.md`（Concept，evidence: moderate）：DOMS 是什么（离心运动诱发的肌肉损伤，不是乳酸）、12–24 h 起病 / 24–72 h 高峰 / 5–7 天消退的病程、重复运动效应（repeated-bout effect）、为何酸痛既不能很好代表训练质量也不能代表肌肉损伤，以及没有任何手段能可靠消除它的诚实结论。放在 `recovery/` 与其他酸痛处理页面一起，而非 `concepts/`。(2) `concepts/exercise-induced-bronchoconstriction.md`（Concept，evidence: moderate，带标准 Not-medical-advice callout）：EIB 患病率（一般人群 5–20%，精英运动员 30–70%，常无哮喘诊断）、为何症状诊断不可靠而需要 ≥10% FEV₁ 下降的客观测试，以及管理（运动前热身、寒冷时用加热加湿口罩、运动前用 SABA、每日 ICS）。(3) `concepts/training-intensity-zones.md`（Concept，evidence: strong）：把各区间模型联系起来的概念参考——两个阈值（LT1/VT1、LT2/VT2）划分三个强度域，3、5、7 区间体系与 %HRmax/%HRR/%LTHR/RPE/谈话测试锚点如何对应到这一骨架（附映射表），以及边界数字是约定而非生理的警示。范围刻意限定以避免与 `heart-rate-and-effort-training.md` 重复，后者保留实操做法并链接到新参考页。

新增四个新来源页（`cheung-2003-doms`、`hyldahl-2017-repeated-bout`、`aggarwal-2018-eib`、`parsons-2013-ats-eib`）；全程复用既有来源（Khassetarash 2021、Dupuy 2018、Faude 2009、Seiler 2010、Stöggl & Sperlich 2015、Friel、Karvonen、Quinn & Coons、Chen 2002、Poole 2016、Jones 2010、Storoschuk 2025、Eklund 2022）。在十一个既有页面接入互链，并把三个页面加入 concepts、recovery、来源与主索引。

## [2026-06-25] add | 鞋底几何（滚动弧、落差与堆叠）

新增 `gear/shoe-geometry.md`（Gear，evidence: moderate），填补鞋类板块一直比划却没说清的缺口：“几何”在 `carbon-plate.md` 和 `peba-foam.md` 中被当作泡棉-碳板-几何协同的第三要素提起，却从未被定义，滚动弧与趾骨上翘更是无处出现。页面涵盖堆叠高度（更厚的柔软堆叠提升经济性，超过 40 mm 上限后另论）、跟趾落差（无可靠的总体伤病影响；主要是舒适与习惯），以及滚动弧与趾骨上翘（对经济性的独立贡献，临床上用于卸载前掌，并谨慎提示习惯性卸载可能削弱足部），最后与泡棉和碳板闭合协同回路。新增五个来源页（Tankink 2024 滚动弧与经济性、Sichting & Holowka 2020 趾骨上翘、Malisoux 2016 落差 RCT、Baumann 2025 堆叠高度、Menz 2016 临床滚动弧卸载），并复用 Kobayashi 2025、Healey & Hoogkamer 2022、World Athletics regs 与 Tenforde 2023。从 running-shoes、carbon-plate、peba-foam、super-shoes、barefoot-running 和 biomechanics-and-gait 接入行内与 Related 交叉链接，并把该页面加入装备、来源与主索引。

## [2026-06-25] add | 镁；其他电解质

新增 `nutrition/magnesium.md`（Substance，evidence: weak，带 Not-medical-advice callout），填补一个显眼的缺口：被营销最多的跑步补剂之一此前完全不在 wiki 中，连提都没提。编辑方针按本知识包立场：镁是真实的生理问题，真正的缺乏会损害成绩，但在充足饮食之上再补充作用甚微——无耐力收益、无可靠的痉挛效应，睡眠证据也只有薄弱且混杂的结果。内容涵盖谁真正有风险（受限饮食、低能量可获得性、汗液与尿液流失）、每条声称上营销与证据的差距，以及食物优先的指导与剂型、通便剂量的警示。三个新来源页：Heffernan et al. 2019（Nutrients 矿物质综述，无耐力收益）、Garrison et al. 2020（Cochrane，镁不太可能帮助痉挛且不存在运动痉挛试验）、Rawji et al. 2024（Cureus，睡眠证据薄弱）；复用 Schwellnus 与 IOC 共识声明。

另外扩充了 `nutrition/hydration-and-electrolytes.md`（此前只讨论钠），加入“其他电解质呢？”章节：汗液主要是水与氯化钠，而钾、镁、钙流失量小得多，正常三餐即可补回，没有良好证据表明运动中补充它们对成绩或痉挛有帮助。锚定于 Thomas et al. 2016 ACSM 立场声明，并与新的镁页面交叉链接。把镁接入营养、来源与主索引，以及 evaluating-supplements、supplements-that-dont-hold-up 和 hydration-and-electrolytes。

## [2026-06-25] add | 营销套路（编辑性元页面）

新增 `nutrition/the-marketing-playbook.md`，一个独立的编辑性页面，谈的是本知识包非商业立场所要抵制的做法：补剂与小器械行业如何为并不存在的问题贩卖确定性和速效方案。列出了反复出现的套路（制造问题、承诺解法、借用科学语言、挥舞生物标志物、指向某位精英、推销订阅）、跑者为何特别易感（勤勉、被误用的边际收益观念、个体差异的逃生舱口）、各种破绽，以及结尾的“并非虚无主义”提示，指回少数确实有效的手段。刻意跨领域，链接到营养（BCAAs、酮体、Nomio、薄弱补剂货架、镁）、装备（压缩服饰、虚荣指标）与恢复（筋膜枪、加压靴）中的既有案例。

一种新的页面原型：不做经验性标题论断的编辑/元页面，因此不带 `evidence:` 等级，用普通 `[!warning]` 横幅代替证据横幅。在 `CONTRIBUTING.md` 的 Evidence grading 下记录了这一例外。无新来源页（该页面以 wiki 自身已分级的页面作为例证）。从 evaluating-supplements、supplements-that-dont-hold-up、recovery-modalities 和 the-basics 接入入站链接，并加入营养与主索引。

## [2026-06-25] split | 补水与电解质拆分

把 `nutrition/hydration-and-electrolytes.md` 拆成两个页面，因为合并页在两个截然不同的证据基础上顶着单一 `evidence: strong` 横幅。补水实践（按口渴喝水；过量饮水才是真正的危险；有争议的 2% 规则）确实是 strong；电解质*补充*则不是。对电解质一侧做了调研以诚实定级，而非凭编辑直觉：孤立的钠不改善成绩（凉爽条件计时赛）、161 km 超马中的钠摄入未能预防痉挛、脱水或低钠血症（Hoffman & Stuempfle 2015）、预防痉挛的声称基本被推翻（Schwellnus），只有一条薄弱的实验室信号显示碳水-电解质饮料延迟实验诱发的痉挛而多数人仍会痉挛（Jung et al. 2005）。这对应本知识库对 `weak` 的定义（营销超出数据），与压缩服饰和 BCAAs 同级。

新页面：`nutrition/hydration.md`（Substance，evidence: strong）和 `nutrition/electrolytes.md`（Substance，evidence: weak，带 Not-medical-advice callout 并指向营销套路页面）；旧的合并页被删除，所有入站链接重新指向（以补水为主的引用指向 hydration，以盐和痉挛为主的指向 electrolytes，少数两者都指）。新增两个来源页（Hoffman & Stuempfle 2015；Jung et al. 2005），复用 Hew-Butler、Goulet、Schwellnus、WHO sodium、sweat-sodium 和 Thomas 2016。更新营养索引（hydration 留在证据充分的层级，electrolytes 移到证据薄弱层级）、主索引与来源索引。重新指向的页面：heat-illness、thermoregulation、heat-acclimation、hydration-carriers、sauna、alcohol、recovery-nutrition、pre-race-fuelling、in-race-carbohydrate、practical-niggles 和 magnesium。

## [2026-06-25] add | 跑面、训练辅助手段、约束理论、早发育与晚发育者

新增四个带已核实来源的内容页。`techniques/running-surfaces.md`（Technique，moderate）：跑者会根据地面硬度调整腿部刚度（Ferris 1998），所以跑面是比民间说法更弱的伤病因素；软地面更耗能（沙地约为草地的 1.6 倍，Pinnington & Dawson 2001）；另有一节区分室内与室外跑道，把弯道代价（Taboga & Kram 2019，保持跑面一致）与回能跑道面（McMahon & Greene 1979 调校跑道）分开，更正了早先过于简化的室内<室外<公路排序。`techniques/training-aids.md`（Technique，limited）：栏架/迷你栏、敏捷梯（未证实，Afonso et al. 2020）、雪橇与降落伞（冲刺工具，无距离迁移）与弹力带；有证据的路径是专项练习、增强式训练与力量训练。`concepts/theory-of-constraints.md`（Concept，limited）：把 Goldratt 的瓶颈框架应用于训练限制因素而非某项力量，以各决定因素作为候选约束并附诚实的警示。`concepts/early-and-late-developers.md`（Concept，moderate）：快速上升者 vs 缓慢酝酿者、少年期成功难以预测成年期，以及成年组的相对年龄效应反转（Brustio et al. 2023）。

七个新来源页（Ferris 1998、Pinnington & Dawson 2001、Taboga & Kram 2019、McMahon & Greene 1979、Afonso et al. 2020、Goldratt 1984、Brustio et al. 2023）。把四个页面全部接入其子索引、主索引与来源索引，并带互链（treadmill-running、strides-and-drills、train-for-your-ability、youth-running）。同一天早些时候：修复了损坏的本地 git refs（`refs/heads/main` 和 `refs/remotes/origin/main` 被文件系统故障清零），恢复到最近一次推送的提交，并修复了完整 lint 发现的交叉链接缺口。

## [2026-06-26] add | 按距离的 Event 页面（800 米至马拉松）

在 schema（`CONTRIBUTING.md` 的页面类型词汇）中新增 `Event` 类型，用于把一个比赛距离当作整体处理：其能量需求、主导限制因素与训练方法。创建 `events/` 目录及其索引与七个 Event 页面：`the-800m`、`the-1500m-and-mile`、`the-3000m`、`the-5k`、`the-10k`、`the-half-marathon` 和 `the-marathon`。每篇都是深入的分支（能量系统占比、决定胜负的能力、课次组合与强度分布、配速与补给），链接回共享的概念页而非重新推导，`distance-specific-training` 作为枢纽。超级马拉松保留其既有的 `techniques/ultra-and-trail-training.md`。

Event 页面刻意省略 `evidence:` 等级，代之以普通 `[!note]` callout，因为事件页是综合性的，从其所链接的概念页与技法页提取已分级的论断；给一个距离单一等级只会把这些论断压平并重复。这一豁免与既有的元页面豁免一起记录在 `CONTRIBUTING.md` 的证据分级部分。

## [2026-06-26] add | 手法与被动伤病治疗（枢纽 + 六个页面）

填补一个显眼的缺口：跑者为疼痛和伤病求助的、由从业者操作的一簇手法治疗（脊椎按摩、整骨疗法、ART、干针、针灸、冲击波、拔罐、Graston、k-tape）几乎完全缺席，只有 `common-overuse-injuries.md` 中顺带一提冲击波。在 `injury/` 下新增一个枢纽页加六个页面，每个都按证据诚实分级。`manual-and-passive-therapies.md`（Technique，limited）是带证据分级的综览，k-tape 条目行内呈现；`shockwave-therapy.md`（moderate）是唯一突出的有效手段，作为慢性肌腱病与顽固性足底筋膜病的辅助；`chiropractic.md` 与 `osteopathy.md`（均 limited）共享脊柱手法的证据（对腰痛有小幅短期益处，与运动相当），半脱位理论与颅骨整骨被标为缺乏支持；`dry-needling.md`（limited）与 `acupuncture.md`（contested）涵盖针刺的短期镇痛，附“效果略优于假针对”的警示；`soft-tissue-therapies.md`（weak，按编辑立场带一个“这个页面为何存在”的薄证据 callout）把 ART、Graston/IASTM 与拔罐合并为证据单薄的挂牌软组织疗法。全程编辑方针：真实但短期、大多是非特异性缓解，负荷才带来持久效果，冲击波是配得上其等级的例外。

创建九个新来源页：Rubinstein 2019（BMJ，SMT 慢性腰痛）、Paige 2017（JAMA，SMT 急性腰痛）、Vickers 2018（针灸 IPD 荟萃分析）、2020 年颈部干针综述、2022 年 ESWT 跟腱综述与 2023 年 ESWT 肌腱病/足底荟萃、Parreira 2014（Kinesio Taping）、2022 年拔罐综述与 2019 年 IASTM 综述。另有三个来源来自用户在建设过程中提供的链接：Davis et al. 2020（运动按摩系统综述，也引用进 `recovery/massage.md`），以及两份恢复实践调查（Bezuglov 2021、Braun-Trocchio 2022），仅在枢纽页作为流行度信号使用，标为使用与感知而非疗效。把该板块接入 `injury/index.md`（新增“Treatments and therapies”部分）与主索引，在 `tendinopathy.md`、`achilles-tendinopathy.md`、`plantar-fasciopathy.md` 和 `common-overuse-injuries.md` 加入冲击波交叉链接，并从 `recovery/massage.md` 与 `recovery/recovery-modalities.md` 链接到枢纽页。

## [2026-06-26] expand | 治疗页面加深到统一的证据标准

根据用户引导，提升六个治疗页面，使每个都带有机制、针对具体病症的证据与安全章节，而非单一标题来源，从彻底重建 `dry-needling.md` 开始（新增 Gattie 2017 荟萃分析、假针对/安慰剂设计问题、针对跑者足跟痛与小腿触发点的证据、触发点警示，以及包括罕见气胸风险在内的安全章节）。随后让其余页面达到同等深度：`shockwave-therapy.md`（机械转导/新生血管/镇痛机制、一项双盲足底筋膜炎 RCT、髋与骨盆肌腱病、禁忌症）、`chiropractic.md`（手法是神经生理作用而非复位、颈源性头痛证据、以及通过 Cassidy 2008 诚实框定的颈椎手法卒中担忧）、`osteopathy.md`（Franke 2014 的 OMT 治腰痛综述与来源规范的颅骶疗法 debunk）、`acupuncture.md`（腺苷/阿片/下行抑制机制、膝骨关节炎与偏头痛的逐项假针对比较，以及安全性）和 `soft-tissue-therapies.md`（ART 腘绳肌柔韧性证据显示相对通用对照无优势）。

新增十三个新来源页：Gattie 2017、Cotchett 2014（足底干针 RCT）、一份干针安全综述、Gollwitzer 2015（聚焦式 ESWT 足底 RCT）、2025 年 ESWT 髋骨盆综述、一份 ESWT 安全/机制综述、2020 年颈源性头痛 SMT 综述、一份颈椎手法卒中风险来源（Cassidy 2008 加系统综述）、Franke 2014（OMT 治腰痛）、一份颅骶疗法综述来源、一份针灸机制综述、NCCIH 针灸概览，以及 ART 腘绳肌伸展性评估。对新来源做了交叉适用性检查：把 Gollwitzer 足底 RCT 接入 `plantar-fasciopathy.md`（该页已讨论冲击波），并从 `shockwave-therapy.md` 向 `muscle-strains.md` 加入一条导航性 Related 链接；髋/骨盆证据针对的是近端腘绳肌肌腱病，而非该页所讲的急性撕裂，因此没有把引用论断硬塞进去，其余新来源都是治疗页专属。重新生成 `sources/index.md` 的 Injury 与 Recovery 部分，按字母顺序列出全部十六个新条目。

仅复用既有来源，无新收录：Spencer & Gastin 2001（能量占比，800 米 66% / 1500 米 84% 有氧）、Baker 2010（定性的有氧主导、缓冲辅助）、Haugen 2022（共享的轻松跑量基础）、Casado 2022（金字塔与极化分布沿连续谱的比较）、Sandford 2019（用于 800/1500 的无氧速度储备）、Abbiss & Laursen 2008 与 Grivas 2025 和 Hanley 2016（配速）。重新接线枢纽页：`distance-specific-training` 的逐项条目现链接各事件页并新增 events 索引指引；从 `race-pacing` 和 `energy-systems` 加入互链。在主索引新增“Racing distances”部分。

## [2026-06-26] fix | Event 页面：配速标签以完赛时间为条件

更正了 Event 页面中随能力而变的夸大说法。配速到生理的映射（5 公里是 VO₂max 项目、半马是阈值强度）只对完赛时间与该强度的生理时长相匹配的跑者成立；可持续强度由时长而非距离决定（`concepts/critical-speed-and-power.md`），所以 35 分钟的 5 公里或两小时的半马，实际强度远低于标签所示。在 `techniques/distance-specific-training.md`（枢纽页）新增“配速标签以具有竞争力的完赛时间为前提”一节，一次性给出完整解释，来源指向 critical-speed-and-power 与 lactate-threshold。对事件页的论断加限定并链回该节：重写半马的阈值句与 5 公里的 VO₂max 配速论断，修正 10 公里 VO₂max 上限的框架与 3000 米，并轻改 1500 米、800 米与马拉松（具有竞争力的完赛时间措辞；马拉松注明精英略低于阈值比赛而多数人在阈值下跑）。在 events 索引导语中加入该警示。无新来源。

## [2026-06-29] audit | 全面来源准确性与论断夸大审计

审计了整个知识包：每个来源页对照其一手材料核查，每条被引用的内容论断对照其来源核查。未发现捏造的论文，但本轮发现 69 处主要与 113 处次要的来源出入（引用 URL 指向错误论文、作者或标题张冠李戴、以及颠倒或夸大所引研究的摘要），另有 211 项内容论断发现。更正了 69 处主要出入中的 67 处、全部 16 条高严重度内容论断，以及 263 项次要/中/低发现，并处理了继承来源错误的内容页；`sources/index.md` 与入站引用已同步更新。两处主要出入（`sports-med-open-2023-sleep-injury`、`garcia-pinillos-2020-stryd`）与一组纠缠项（重复来源页、付费墙数据、作者 slug 重命名）仍记录在案待跟进。提交为 3632eb2 和 5ad6eb8。
## [2026-06-29] expand | 缺口分析：新增 54 个荟萃分析与共识声明

对 168 个内容页做的一次多 agent 缺口分析，找出了知识库未引用但应引用的、有力且时效的荟萃分析、系统综述与共识声明，以升级来源单薄或已被取代的论断。收录了优先级最高的 54 个，每个都对照一手文献重新核实，并接入其加强的论断，在编辑规范适用处取代较弱的单一研究或叙述性引用。新增涵盖热（Periard 2021 共识、Waldron 2021）、性别差异（Hunter 2023 ACSM 共识）、跑步经济性与步态（Van Hooren 2024、Doyle 2022）、营养（ISSN 蛋白质立场、Morton 2018、Gejl 和 Nybo 2021）、伤病（Correia 2024 umbrella、Relph 2022 Cochrane、Chimenti 2024 跟腱指南）与恢复（Li 2024 umbrella、Pinero 2024）。提交为 53b3ac6 及后续批次。
## [2026-06-29] audit | 新增来源的核实与索引重排

对照一手材料审计了缺口填补中新增的全部 80 个来源，并核查每个的内容页引用：58 个核实无误，20 处次要与 2 处主要出入已更正（例如补全 Bell et al. 2018 关于运动专项化的相对风险数字）。把 sources/index.md 在各部分内按字母重排，以吸收新条目与早先的 slug 重命名。二十三条可选的额外放置建议记录在 _audit/ 中待后续复查。
## [2026-06-29] cleanup | 完成审计与缺口填补的跟进

接入了新来源审计给出的额外放置交叉引用，解决了遗留的内容跟进（为所引来源不支持的论断重新找来源或改写），重命名四个误标的来源 slug（flatt → ghazzawi、healey-hoogkamer 年份改为 2022、quirk → ashdown-franks、blagrove → sandford），收录了最后一个低优先级候选与三个佐证来源（Cosgrove 2013、Wolfe 2017、Albillos-Almaraz 2025）。重新排序并去重 sources/index.md；完整性检查确认无孤立来源、索引或内容链接无损坏。一组无法在无全文访问下解决的付费墙数据与结构性事项记录在 _audit/ 中。
## [2026-06-29] cleanup | 逐来源的跟进更正

解决了更多被标记的事项，其中数项由全文复查触发：合并一个重复的跑步伤病 umbrella 综述页（保留 Correia 2024，删除 Knierim-Correia 重复页）；把无氧速度储备来源从从业者博客重新指向同行评议的 Sandford、Laursen 和 Buchheit 2021 Sports Medicine 综述；把 Daniels Running Formula 的引用年份更正为 2021；把 ESWT 安全来源页精简回其综述明确陈述的三项禁忌，并新增 Tenforde et al. 2022（PM&R 最佳实践）以给出更广的临床禁忌清单；更正 Hopke 2022，其摘要颠倒了综述的发现——合身的 N95 口罩减少污染物暴露并改善心肺指标。索引重排；完整性检查干净。
## [2026-06-29] cleanup | 把合成的选鞋来源拆回其真实论文

选鞋证据来源页把三项不同的研究打包在一个 URL 下。用归属规范的来源页替代——Nigg et al. 2015（偏好运动路径与舒适度过滤）、Malisoux et al. 2015（跑鞋轮换，伤病风险约低 39%）和 Willems et al. 2021（运动控制鞋与内翻相关伤病）——并把 running-shoes 与 trail-running-shoes 上的每条论断重新引用到其实际来源。另确认了 parkrun 心理健康来源已正确重命名为 ashdown-franks-2023。

## [2026-06-29] cleanup | 对照全文关闭剩余的审计跟进

解决了最后残留的 NEEDS_HUMAN 项，多数对照粘贴进会话的全文核实，并扩充了单薄的来源页，使每个都记录其内容所引用的数字。Maughan 2018（食物优先立场、受支持补剂的短名单、污染/反兴奋剂风险）现支撑 `evaluating-supplements`；Burke 2011（禁食一夜使肝糖原降低约 25%；24 小时糖原恢复由总摄入量而非时机决定）支撑 `pre-race-fuelling` 和 `recovery-nutrition`；Aimar 2024 记录约 400–700 km 模拟磨损后特定强度平均损失约 42%；Mujika 2000 记录 4–14% 的短期 VO₂max 下降；Kelemen 2024 记录其 Table 2 定义的 2.0–4.0 mmol/L 阈值区间（更正了一条误称未给出乳酸切点的注释）。创建了 McLean et al. 2013 来源页，并修复了曾被归于 Chapman 1998 的高原训练可重复性引用（r ≈ 0.21）。把 Canova 传记弱化为“dozens of athletes to world-class performances”（Davis 2011 的措辞，不列举奖牌），并从 `heat-acclimation` 的稳妥适应清单中移除有争议的约 4–7% 血浆容量数字。把 Midgley 2007 的 slug 从 `long-run` 改为 `determinants`（该论文是广泛的 VO₂max/乳酸阈/经济性综述，不是关于长距离跑的）。至此审计整改完成：每个被标记的来源与内容论断都已更正或确认，未决项为零。跨 1d4f2ec、1a0dd17、5606982 和 bf36d05 提交。

## [2026-07-01] ingest | 薄荷醇与高温下的耐力表现

新增 Substance 页面 `nutrition/menthol.md`（evidence: limited），讲薄荷醇作为主观降温辅助。诚实的结论：薄荷醇通过激活 TRPM8 冷受体可靠降低主观热感觉，但不改变核心体温、出汗率或心率，成绩收益很小，合并后不显著，在干燥高温与静止空气中最清晰。创建四个来源页：Keringer et al. 2020（热感觉荟萃分析，17 项研究/177 名运动员；TS −1.65）、Gavel et al. 2024（含漱荟萃，10 项研究；SMD 0.12，ns）、Zhu et al. 2026（途径网络荟萃，湿度为关键调节因子，GRADE 低至极低）与 Stevens et al. 2016（干净的跑步阳性 RCT：0.01% 含漱在 33 °C 下改善 5 公里成绩，而冰浆无效）。用正文警示标出安全上的脱节——薄荷醇削弱的是感受而非实际热应激——并交叉链接到 `concepts/thermoregulation.md` 和 `concepts/heat-illness.md`。更新 `nutrition/index.md`、根 `index.md` 和 `sources/index.md`。

## [2026-07-01] ingest | 结缔组织与恢复类物质，另加一个期刊参考页面

应一个关于胶原之外物质、以及知识库中反复出现哪些期刊的问题，新增四个内容页。三个 Substance 页面：`nutrition/exogenous-lactate.md`（evidence: weak）——乳酸确实是被穿梭利用的燃料，但一项双盲交叉试验（Bordoli et al. 2024，120 mg·kg⁻¹ 乳酸钙）升高了碳酸氢盐、降低 RPE，却未改善计时赛成绩并引起明显胃肠不适，所以它与酮酯同类，属于“有机制无递送”；`nutrition/tart-cherry.md`（evidence: moderate）——Montmorency 花青素对力量/恢复有中等益处（Front Nutr 2026 范围综述），对耐力有一丝信号（Gao & Chilibeck 2020，10 项试验），带有与维生素 C/E 相同的抗氧化钝化警示，因此时机很重要；`nutrition/ashwagandha.md`（evidence: weak）——一项 VO₂max 荟萃分析（Pérez-Gómez et al. 2020，+3.00 mL·kg⁻¹·min⁻¹，I²=84%，GRADE 低，全部试验来自印度）与一项贝叶斯成绩荟萃（Bonilla et al. 2021），因小型且与产业相关而评为 weak，并标出肝毒性/甲状腺安全问题，其压力/睡眠方面的证据比增力方面更扎实。一个元/参考类 Concept 页面 `concepts/sports-science-journals.md`（无证据等级，按元页面豁免用普通 callout），讲一项研究的发表载体有多重分量：可信立场声明在哪里发布（ISSN、ACSM/AND/DC、经 BJSM 的 IOC）、应用与临床的分野，以及对高产量开放出版商的特刊同行评审警示（Frontiers 概览；Fränti 2024 关于 MDPI），并给出实操规则——按研究、评审途径与可重复性加权，而不是按出版商名字。

创建六个来源页（Bordoli 2024、Pérez-Gómez 2020、Bonilla 2021、Gao & Chilibeck 2020、Frontiers Media 概览、Fränti 2024），并把此前单薄的 `tart-cherry-2026.md` 存根扩充至合规（摘要、关键要点、涉及页面）。把这些页面接入 `nutrition/index.md`（tart cherry 归入 Other substances；exogenous lactate 与 ashwagandha 归入 Poorly evidenced）、`concepts/index.md` 和 `sources/index.md`（为两个出版类来源新增“Reference and methods”部分）。经路径检查，ashwagandha 的 stress-and-life-load 链接更正为 `recovery/`。

## [2026-07-01] ingest | Haïda et al. 2013、温度与非马拉松比赛距离

由一个关于温度对成绩的影响是否在马拉松之外被研究过的问题引发。新增一个 Source 页面 `sources/haida-2013-sprint-middle-distance-temperature.md`，分析 100 m–1500 m 顶级成绩（2002–2008 加世界纪录），发现短跑与中距离区间在约 23 °C 有温暖的成绩最优，与马拉松的凉爽最优相反。这给知识包带来第一个非马拉松的温度-成绩锚点；此前的证据（El Helou 2012、Scheer 2021）只涉及马拉松。把随项目而异的最优温度织入 `concepts/thermoregulation.md`（一段新文字对比马拉松与短跑/中距离的最优，并指出一手数据中 5000 m/10000 m 的空白）和 `techniques/race-pacing.md`（高温调整随距离而变）。更新 `sources/index.md`。

## [2026-07-01] expand | 缺口分析页面：动机、痉挛、比赛战术、越野跑、呼吸、污染、夜跑、CBD、姜黄素、CGM

为回答一个关于缺失概念的缺口分析问题，新增 10 个填补横向空白的内容页，每个都按证据分级。`concepts/motivation-and-adherence.md`（moderate）把坚持框定为真正的限制因素，涵盖自我决定理论、习惯形成（Lally 的中位数约 66 天，跨度很大）、执行意向与目标类型，并诚实说明游戏化的局限。`injury/muscle-cramps.md`（contested）把神经肌肉控制理论与基本被推翻的脱水-电解质理论并置，指出镁与电解质治不了痉挛，并介绍泡菜汁反射。`techniques/racing-tactics.md`（moderate）把战术与配速分开，涵盖跟风成本（约 8%）、集团跑、冲刺时机以及战术如何随项目变化。`events/cross-country.md`（Event，普通 callout）解释为何地形抬高能量成本、为何该项目按用力而非配速跑，以及钉鞋与地形专项训练的理由。`techniques/breathing-and-respiratory-training.md`（limited）论证呼吸系统很少是限制因素、呼吸肌训练效应温和且依赖测试、鼻呼吸与“高原”面罩未经证实。`nutrition/supplement-contamination.md`（strong）是功效页面的安全伴侣：在那项里程碑研究中约七分之一补剂含未申报的类固醇，反兴奋剂实行严格责任，批次认证降低但不能消除风险。`techniques/running-in-the-dark.md`（limited）解释生物运动显眼度胜过静态背心，日间用荧光材料、夜间用逆反射，全部借鉴自行车与行人研究。`nutrition/cbd.md`（weak）记录运动员证据的缺失、标签混乱的市场与 THC 兴奋剂风险。`nutrition/curcumin.md`（limited）涵盖酸痛与损伤的小幅减轻、生物利用度的坑与抗氧化钝化问题。`gear/continuous-glucose-monitors.md`（weak）列出健康跑者中成绩证据的缺失与运动中准确性差。

创建 31 个来源页，每个都对照一手文献核实，包括 Lally 2010、Ma 2023、Gollwitzer & Sheeran 2006、Miller 2010（泡菜汁）、Illi 2012 和 HajGhanbari 2013（呼吸肌训练）、Dempsey 2006、Dallam 2018 和 2020、Geyer 2004、Martínez-Sanz 2017、Cohen 2021、WADA 与 USADA 指南、McCartney 2020、Bonn-Miller 2017、Fang & Nasir 2021、Fernández-Lázaro 2020、Bowler 2023、Bauhaus 2023、Pugh 1971、da Silva 2022、Sandford 2019、Konings & Hettinga 2018、Sassi 2011、Joachim 2024、Kerr 2016、Wood 2012、Edewaard 2020 以及一份 2022 年行人照明分析。把新页面接入 `sources/index.md`（29 个新条目）、六个目录索引、根 `index.md`，以及 electrolytes、magnesium、evaluating-supplements、antioxidant-supplements、race-pacing、mental-training、cardiovascular-and-respiratory-adaptations 和 delayed-onset-muscle-soreness 的入站 Related 链接。文字是在 clear-writing skill 加载前起草的，随后重写以去除破折号与其他毛病。另把误命名的 `sources/schwellnus-cramps.md`（其正文实为 Miller et al. 2022 的痉挛病因综述）重命名为 `sources/miller-2022-cramps-aetiology.md`，并把其四条入站链接（muscle-cramps、electrolytes、magnesium 与来源索引）重新指向。

## [2026-07-01] ingest | Scoon et al. 2007、运动后桑拿与热适应

关闭用户标记的交叉链接与来源缺口：`recovery/sauna.md` 声称桑拿是热适应的递送途径，但 `techniques/heat-acclimation.md` 既未支持该论断也未链接桑拿页，而桑拿页本身是孤立页面。新增一个 Source 页面 `sources/scoon-2007-sauna-runners.md`（一项小型 n=6 交叉试验：三周跑后桑拿把血浆容量扩大约 7%、耐力提高约 1.9%）。在 `recovery/sauna.md` 和 `techniques/heat-acclimation.md` 都引用它，重写热适应段落以承认反复的运动后桑拿是正当的适应途径（区别于证据薄弱的恢复论断），并把桑拿页加入热适应的 Related 列表，使链接成为互链。

## [2026-07-01] ingest | Mantzios et al. 2022、按项目的天气与耐力表现

由同一个非马拉松温度问题和用户提供的来源引发。新增 `sources/mantzios-2022-weather-endurance-disciplines.md`，对 1258 场锦标赛赛事（马拉松、50 km 与 20 km 竞走、10000 m、5000 m、3000 m 障碍）按项目分析，发现 7.5–15 °C 的 WBGT 最优区间，且每度惩罚与距离并不成比例（50 km 竞走约 1.1%、马拉松约 0.2%、5000 m 约 0.3%、10000 m 约 0.04%）。这是本知识包对 5000 m 与 10000 m 高温惩罚的首个直接测量。更新 `concepts/thermoregulation.md`（用 Mantzios 的数字替换早先“未直接测量”的说法），并更正 `techniques/race-pacing.md`——该来源显示其早先“高温惩罚随距离放大”的框架过于简单。两个新来源都加入 `sources/index.md`（Training 部分）。

## [2026-07-01] lint | 交叉链接缺口清扫：孤立页面与提及未链接

基于整个知识包构建链接图，跑了一轮评审以找出接线不佳的页面，起因是桑拿/热适应的缺口。通过从最相关页面的 Related 列表加入一条入站链接，修复了每个孤立页面（只能从索引页到达）：plant-based-running（来自 iron）、alcohol（来自 recovery-nutrition）、ashwagandha 与 sports-science-journals（来自 evaluating-supplements）、continuous-glucose-monitors（来自 in-race-carbohydrate）、trail-running-shoes（来自 ultra-and-trail-training）、blood-flow-restriction（来自 return-to-running）、naps（来自 sleep）、run-walk-method（来自 the-marathon）、running-in-the-dark（来自 cold-weather-running）、pregnancy-and-postpartum-running（来自 the-female-runner）、exogenous-lactate（来自 ketone-esters），以及 marius-bakken（来自 double-threshold）。在既有提及处加入四条行内链接：Matt Fitzgerald（training-philosophies）、Tim Noakes（fatigue-mechanisms）、plyometrics（running-economy）和胶原肽（tendinopathy）。评审中的六处候选缺口经检查被否决，因为已链接或属牵强（例如 vo2-kinetics 已链接 warm-up，training-intensity-zones 已链接极化训练）。无新页面或新来源；16 个页面仅改链接。

## [2026-07-01] lint | 来源层面的修复：重复合并、未被引用的来源、一处重复事实

完整 OKF 健康检查。frontmatter、类型词汇、索引与 log 完整性全部通过；对内容页的语义扫描未发现矛盾。处理了余下的发现。合并了各以两个 slug 收录的两篇论文：把 `thomas-2016-nutrition-athletic-performance` 并入 `thomas-2016-acsm-nutrition`（同一份立场声明在两本期刊合发；补充赛前餐细节与两个 DOI，重新指向 pre-race-fuelling），并删除 `dupuy-2018-active-recovery` 保留 `dupuy-2018-recovery-meta`（同一个 PMC5932411 荟萃分析；重新指向 active-recovery）。把全部七个未被引用的来源页各在其支撑的论断处引用接入：Wilber 1996 和 Bushman 1997 作为被取代的 1990 年代深水跑试验（cross-training）、Fyfe 2019 关于力量与增肌（cold-water-immersion）、Tainio 2016 的污染临界点数字（air-quality）、Staiano 2023 作为开创性的脑耐力试验（mental-training）、Jowett 2017 关于需求支持型教练（coaching），以及 Partyka 2021 关于离心下坡损伤（ultra-and-trail-training）。通过让 `recovery-nutrition` 拥有糖原补充时机、`protein-and-recovery` 拥有蛋白质/合成窗口证据（各自指向对方而非复述）解决了那一处重复事实发现。净结果：删除两个来源页，编辑十二个内容/来源页，`sources/index.md` 精简两行。

## [2026-07-01] ingest | HMB 重新评估并升为独立页面

由用户分享的一份 ISSN 关于 HMB 的立场声明引发。收录三个新来源：ISSN 立场声明（[Rathmacher et al. 2024](sources/rathmacher-2024-hmb-issn.md)，剂量/安全/恢复，偏重抗阻）、一项 2025 年补剂网络荟萃分析（[Deng et al. 2025](sources/deng-2025-supplement-network-meta.md)，30 项 RCT/693 名运动员，有氧零结果的制衡）与一篇肌肉损伤恢复小综述（[Kim & Kim 2022](sources/kim-2022-hmb-muscle-damage.md)，20 公里跑的 CK/LDH 发现）。创建 `nutrition/hmb.md`（Substance，evidence: limited），把 HMB 当作肌酸来看但低一个层级：分裂的耐力信号（Fernández-Landa 阳性 vs Deng 零结果，以训练负荷协调）、更稳的肌肉损伤恢复收益、温和的无氧功率，且无水分滞留代价。从 `supplements-that-dont-hold-up.md` 中完全移除 HMB（它属 AIS Group B，而非旧条目所称的 Group C；在一个主旨为“这些没用”的页面上放“已移走”的指引会与重新归类矛盾，而这次移动记录在此）。交叉链接 creatine↔hmb。更新 `nutrition/index.md`（加入 poorly-evidenced，从 don't-hold-up 描述中去掉 HMB）和 `sources/index.md`（三个条目）。

## [2026-07-01] ingest | John J. Davis IV 论文（生物力学、伤病、可穿戴设备）

由用户分享的 Google Scholar 主页与 Davis 的 RunningWritings 步频文章引发。该博客文章本身**未**被用作来源——只用了它引用的同行评议研究，以及 Davis 自己的出版物。新增九个来源页：Davis & Gruber [2019 running exposure](sources/davis-gruber-2019-quantifying-exposure.md)、[2020 injured-runner activity](sources/davis-gruber-2020-injured-runners-activity.md) 和 [2021 leg/joint stiffness](sources/davis-gruber-2021-leg-stiffness-injury.md)；[Davis et al. 2024 in-lab vs real-world gait](sources/davis-2024-inlab-vs-realworld-gait.md)；[Davis 2024 iron comment](sources/davis-2024-iron-comment.md)；以及步频的一手来源 [Luedke 2016](sources/luedke-2016-step-rate-shin-injury.md)、[Kliethermes 2021](sources/kliethermes-2021-step-rate-bsi.md)、[Van Hooren per-step load 2024](sources/van-hooren-2024-per-step-load.md) 和 [Tenforde 2019](sources/tenforde-2019-cadence-leg-length.md)（Van Hooren 的生物力学-经济性荟萃已存在并被复用）。没有任何东西推翻既有论断；这些论文增加新点并强化既有点。更新的页面：`nutrition/iron.md`（铁蛋白益处是连续谱而非阈值效应）；`techniques/cross-training.md` 和 `techniques/return-to-running.md`（受伤跑者是滑向久坐时间而非替代活动，所以交叉训练必须刻意开处方）；`techniques/training-load-management.md`（周里程是粗糙的暴露指标，自报距离偏差 −28% 到 +40%）；`concepts/biomechanics-and-gait.md`（腿长只解释跑者间步频差异的约 20%；腿/关节刚度与伤病的零结果；实验室步态是真实跑步的弱代理；新增“步频与伤病风险”一节，讲低步频作为弱的、有争议的风险因素及其单步负荷机制）；`techniques/treadmill-running.md`（跑步机步态只是粗略代表某位跑者的真实步态）。更新 `sources/index.md`（九个条目）。跳过了 Davis 的可穿戴方法论文（CARL 跑步检测、SEAR 速度估计）与步态复杂性试点研究，因为低于编辑门槛。
