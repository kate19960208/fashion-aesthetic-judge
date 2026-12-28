# Fashion Aesthetic Judge V3.2 — 亚洲通用穿搭「大众美丑安检 + 优中选优」男女双版 Skill

一套平台无关、专门针对**亚洲女性与亚洲男性身材及大众审美共识**的开放 Agent Skill（同一套 Skill 开头先选 **👩 女生版 / 👨 男生版**，后台严格按性别隔离加载），解决穿搭 AI 普遍存在的“彩虹屁放水、无美丑底线、帽饰与服装割裂、推荐一眼丑且重搭仍不达标”问题。

## 核心设计原则

1. **开头显式分流，底层严格隔离**：
   - 首次进入（哪怕发来清晰单人照）先二选一确认 **👩 女生版 / 👨 男生版**（支持代看隔离与随时切换），女生仅读 `references/01~05`，男生仅读 `references/men/01~05`，共享 `references/common/hats-and-accessories.md`（严格性别中立）。
2. **先大众美丑安检，再个性化优中选优**：
   - 固定 **14 个计分子项（比例 35 + 结构版型 25 + 帽饰鞋包 10 + 亚洲配色 30 = 100）** + 精确整数折算公式 `floor((200 × S + D) / (2 × D))`；
   - 三态标记（`applicable / not_applicable / unknown`）+ 最低证据门槛 `D ≥ 60` + 关键部位裁切降级 `provisional`（未戴帽/零配饰极简穿搭绝不误杀！）；
   - **独立根因归并铁律**：同一局部物理缺陷只扣 1 个可见主子项、计 1 条独立根因（禁止同因双锁 62 分）；两个独立缺陷即使共用同一红线码也可独立计数。
3. **100% 面向亚洲男女 + 帽饰适配度补强**：
   - **👩 女生版**：`A/H/O/Y/X` 正面同平面横向宽度比 × 三骨骼 × `144–158cm` 小个子/微胖 + 20 条红线（`R01–R20`）；
   - **👨 男生版**：`T/V/H/O/A` 正面同平面横向宽度比 × 7 类受约束修饰标签 × `165–175cm` 显高/腰腹/窄肩专项 + 20 条含合法风格豁免红线（`M01–M20`）；
   - **🧢 帽饰整体适配度**：评估帽型佩戴力学（遮挡/空鼓/歪斜）、包袋体量、色材呼应、多配饰主次或单件物理功能干涉（取消无实证的固定身高/脸型/件数机械一票否决）。

## 目录结构

```text
fashion-aesthetic-judge/
├── SKILL.md                                # 总控状态机：阶段0分流 + 三档证据 + 14项统一算式 + 分支路由
├── LICENSE                                 # MIT License
├── README.md
├── .gitignore
├── references/
│   ├── 01-redlines-and-rubric.md           # 👩 女版：R01–R20 红线 + 14 项细则 + 风格豁免
│   ├── 02-body-types-and-bones.md          # 👩 女版：A/H/O/Y/X 正面同平面宽比 × 三骨骼
│   ├── 03-asian-color-standards.md         # 👩 女版：亚洲 4 大色盘 + 自然光肤色降级
│   ├── 04-pairing-and-tweaks.md            # 👩 女版：软硬对冲 + 女生帽饰与零成本微调库
│   ├── 05-scene-templates.md               # 👩 女版：4 场景高分母版
│   ├── 06-visual-anchors-schema.md         # 男女分库视觉锚点规范（先按 gender 过滤）
│   ├── common/
│   │   └── hats-and-accessories.md         # 严格性别中立：帽饰佩戴力学 + 5 子项三态 + 根因归并铁律
│   └── men/
│       ├── 01-redlines-and-rubric.md       # 👨 男版：M01–M20 红线（物理合身 + 风格豁免）+ 14 项细则
│       ├── 02-body-types-and-bones.md      # 👨 男版：T/V/H/O/A 正面宽比 + 7 类修饰标签 + 165–175cm 显高
│       ├── 03-asian-color-standards.md     # 👨 男版：Clean Fit 高胜率色盘 + 肤色降级
│       ├── 04-pairing-and-tweaks.md        # 👨 男版：正装休闲中和 + 裤脚落点 + 男生帽镜表包微调库
│       └── 05-scene-templates.md           # 👨 男版：4 场景 × 风格 × 五身型母版（含无图推荐试穿 3 检查点）
├── templates/
│   ├── wechat-brief.md                     # 微信/Muse 极简对话模板（默认 140–220 字，回复“详细”不重评）
│   ├── social-audit-card.html              # 自媒体可视化审片卡（纯数据驱动派生引擎，支持男女/状态/画幅独立切换）
│   ├── tester-feedback-questionnaire.md    # 内测反馈引导规范
│   ├── quick-single-file-prompt.md         # 小白单文件直喂版（完全独立轻量双版）
│   ├── quick-women.md                      # 👩 女生完整独立单文件版
│   └── quick-men.md                        # 👨 男生完整独立单文件版
├── docs/
│   └── index.html                          # 免登录手机端 H5 内测问卷页（GitHub Pages）
├── .github/ISSUE_TEMPLATE/
│   └── tester-feedback.yml                 # GitHub 官方结构化内测问卷表单
└── evals/                                  # 评测协议、JSON Schema、零依赖评分与验包脚本、9 份合成样例
```

## 快速挂载方式

- **Muse（含接入微信）**：上传本仓库纯净 ZIP 包或克隆至 Skills 工作区，发一句：“读取并严格按 `fashion-aesthetic-judge/SKILL.md` 执行”。
- **Claude Code / Codex / OpenClaw**：执行 `git clone https://github.com/kate19960208/fashion-aesthetic-judge.git` 放入 `skills/` 目录。
- **普通小白（豆包 / Kimi / ChatGPT / Gemini，无需加载外部文件）**：
  - 想一套包揽男女 → 拖入 [templates/quick-single-file-prompt.md](templates/quick-single-file-prompt.md)
  - 只测女生（完整细则）→ 拖入 [templates/quick-women.md](templates/quick-women.md)
  - 只测男生（完整细则）→ 拖入 [templates/quick-men.md](templates/quick-men.md)
- **自媒体可视化展示**：用浏览器打开 `templates/social-audit-card.html`，支持一键切换男女案例、红/黄/绿/证据不足与 3:4 / 9:16 画幅。

## 内测反馈问卷（免登录手机页 + 隐私门禁）

- **微信好友免登录直接填（推荐）**：[👉 点此打开 30 秒手机版内测问卷](https://kate19960208.github.io/fashion-aesthetic-judge/)（支持男女分流与帽饰反馈，一键复制微信回执；公开提交到 GitHub 前自带隐私预览确认与敏感词拦截）；
- **GitHub 官方表单直填**：[👉 点此用 GitHub 账号提交](https://github.com/kate19960208/fashion-aesthetic-judge/issues/new?template=tester-feedback.yml)

## 评测脚本、发布文件与隐私风险检查

> **验收状态诚实区分**：
> - **技术交付通过**：仓库文件完整、确定性数学与数据契约回归通过、白名单打包与 `--check-zip` 验包全部通过；
> - **正式审美验收通过**：在技术交付通过基础上，使用**真实双人标注冻结盲测集（男女各 50 图 + 每版 ≥24 帽饰专项）**跑通 `--strict-gate`（合成示例不可代替真实审美效果验收）。

```powershell
# 1. 运行 V3 男女合成样例评估（Python 3.9+，零第三方依赖）
python evals/score_eval.py `
  --dataset evals/sample_demo/v3_men_dataset.sample.json `
  --baseline evals/sample_demo/v3_men_baseline.sample.json `
  --skill evals/sample_demo/v3_men_skill.sample.json

# 2. 发布文件与隐私风险检查（工作树检查 + 白名单打包 + 最终 ZIP 精确清单验包）
python evals/score_eval.py --check-hygiene .
python evals/build_release_zip.py --root . --out ../fashion-aesthetic-judge.zip
python evals/score_eval.py --check-zip ../fashion-aesthetic-judge.zip
```

## 版权与隐私边界

- 本 Skill 所有规则均原创重构，不含原书大段抄录或第三方未授权图片；借鉴的 MIT/Apache-2.0 公开方法论均做概念级抽象重写，零新增运行时依赖。
- 本地图片（`evals/local_images/`、`references/visual_anchors_local/`）、个人路由/偏好档案（`profiles/`）与本地日志（`feedback/`）均受 `.gitignore` 保护，且不会进入白名单构建的发布 ZIP。
