# Fashion Aesthetic Judge — 亚洲女性通用穿搭「大众美丑安检 + 优中选优」Skill

一套平台无关、专门针对**亚洲女性身材与大众审美共识**的开放 Agent Skill，解决穿搭 AI（如 Muse 连接微信、Claude Code、Codex、OpenClaw 等）普遍存在的“爱夸人彩虹屁、没有大众美丑底线、推荐一眼丑且重搭依然不达标”问题。

## 核心设计原则

1. **先大众美丑安检，再个性化优中选优**：
   - 第一关（大众美丑安检门）：强制先提取 5 项客观画面事实，按 **身型骨骼比例（35分）+ 搭配软硬对冲（35分）+ 亚洲配色标准（30分）+ 18 条亚洲一眼丑一票否决红线** 严格拦丑；
   - 推荐模式下，低于 80 分或触发任意红线的候选直接在后台销毁重做，只把全部 ≥80 分的 2–3 套绿牌方案端给用户挑偏好。
2. **100% 面向亚洲女性**：
   - 双层身型坐标系（A/H/O/Y/X 五大身型 × 直筒/波浪/自然三骨骼 × 144–158cm 亚洲小个子与微胖）；
   - 2026–2027 亚洲实拍 4 大高胜率配色母盘与亚洲黄皮领口避雷表；
   - 覆盖 **职场通勤 / 约会 / 休闲 / 松弛感** 4 大高频场景高分母版与不花钱“一招微调”改稿库。

## 目录结构

```text
fashion-aesthetic-judge/
├── SKILL.md                          # 总控状态机与渐进式披露路由
├── references/                       # 蒸馏后的亚洲穿搭硬规则库
│   ├── 01-redlines-and-rubric.md     # 18 条一眼丑红线 + 100 分权重 + 5 级冲突仲裁
│   ├── 02-body-types-and-bones.md    # A/H/O/Y/X × 三骨骼 × 亚洲小个子/微胖修饰
│   ├── 03-asian-color-standards.md   # 亚洲 4 大高胜率色盘 + 黄皮领口避雷与降级协议
│   ├── 04-pairing-and-tweaks.md      # 软硬对冲 + 隐形丑衣服排雷 + 一招微调库
│   ├── 05-scene-templates.md         # 职场通勤/约会/休闲/松弛感高分母版 × 身型适配
│   └── 06-visual-anchors-schema.md   # 本地视觉对照锚点库自建规范（不含第三方图）
├── templates/
│   ├── wechat-brief.md                     # 微信/Muse 极简对话模板
│   ├── social-audit-card.html              # 自媒体可视化审片报告卡（3:4 与 9:16）
│   ├── tester-feedback-questionnaire.md    # 内测 5 问轻量问卷 + 一键传 GitHub 预填链接规范
│   └── quick-single-file-prompt.md         # 小白单文件直喂版（拖进豆包/Kimi/ChatGPT 即可用）
├── docs/
│   └── index.html                          # 免登录手机端 H5 内测问卷页（GitHub Pages 直达）
├── .github/ISSUE_TEMPLATE/
│   └── tester-feedback.yml                 # GitHub 官方结构化内测问卷表单
└── evals/                                  # 50 图亚洲盲测协议 + 自动统计/合规校验脚本
```

## 快速挂载方式

- **Muse（含接入微信场景）**：在 Muse 原生端上传本仓库压缩包或直接克隆本仓库到 Skills 工作区，发一句：“读取并严格按 `fashion-aesthetic-judge/SKILL.md` 执行”。
- **Claude Code / Codex / OpenClaw**：执行 `git clone https://github.com/kate19960208/fashion-aesthetic-judge.git` 放入对应 `skills/` 目录即可自动识别 `SKILL.md`。
- **普通小白（豆包 / Kimi / ChatGPT / Gemini）**：直接把 [templates/quick-single-file-prompt.md](templates/quick-single-file-prompt.md) 拖进聊天框即可开测。
- **自媒体可视化展示**：用浏览器打开 `templates/social-audit-card.html`，修改顶部 `REPORT_PRESETS` 数据即可截图/录屏出图。

## 内测反馈问卷（免登录手机页 + 一键传 GitHub）

- **微信好友免登录直接填（推荐）**：[👉 点此打开 30 秒手机版内测问卷](https://kate19960208.github.io/fashion-aesthetic-judge/)（无需任何账号，点选 6 题后一键复制回执发微信；有 GitHub 账号也可直接一键传到仓库汇总）；
- **在聊天里直接填**：每次测完后对 AI 说 **“填测试问卷”**，AI 会问 5 个超短问题，并自动生成已填好内容的 GitHub 提交链接 + 3 行脱敏微信回执；
- **GitHub 官方表单直填**：[👉 点此用 GitHub 账号直接提交](https://github.com/kate19960208/fashion-aesthetic-judge/issues/new?template=tester-feedback.yml)

## 50 图盲测与发布前合规校验

```powershell
# 运行自带合成示例验证脚本工作正常（Python 3.9+，零第三方依赖）
python evals/score_eval.py `
  --dataset evals/sample_demo/dataset.sample.json `
  --baseline evals/sample_demo/baseline_raw_ai.sample.json `
  --skill evals/sample_demo/skill_judge.sample.json `
  --out-md evals/results/sample_report.md

# 公开发布/打包分享 Skill 前，执行 0 侵权/0 隐私泄露检查
python evals/score_eval.py --check-hygiene .
```

## 版权与合规边界

- 本 Skill 所有规则均基于行业公开体系与实看规律原创重构，不含任何原书大段抄录或原书配图。
- 本地测试图（`evals/local_images/`）、本地正反例参照图（`references/visual_anchors_local/`）与个人档案（`profiles/`）均已加入 `.gitignore`，**对外分享或上传 GitHub 前务必运行 `--check-hygiene` 检查**，严禁打包第三方真人照片。
