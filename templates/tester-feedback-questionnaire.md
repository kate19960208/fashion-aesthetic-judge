# 内测体验问卷与一键上传 GitHub 模板

当用户在测试本 Skill（审片或穿搭推荐完成后），或主动说出“填问卷 / 提交反馈 / 记录测试感受”时，Agent 必须按本模板走完 **30 秒极简 5 问**，并自动生成 **一键提交到 GitHub Issues 的预填链接**（以及无 GitHub 账号兜底的 3 行微信回执）。

> **安全与隐私铁律**：
> 1. 任何反馈摘要与 GitHub 链接中**绝对禁止携带用户真实照片链接、微信号、姓名或隐私路径**；
> 2. 仓库公开且零私钥：绝不在本地脚本中硬编码个人 GitHub Token，统一通过**官方 GitHub Issue 预填链接**（用户点击确认后由 GitHub 官方提交）或用户本机已登录的 `gh issue create` 命令提交。

---

## 第一步：测试完成后给出问卷入口（两种方式任选）

- **方式 A（推荐，微信/手机点开免登录直接填）**：直接把下面链接发给测试者：
  `https://kate19960208.github.io/fashion-aesthetic-judge/`
  （6 题 30 秒点选完成，支持「一键复制发回微信」和「一键传到 GitHub Issues」）
- **方式 B（直接在对话里口头回复 5 个超短问题）**：

```text
这次穿搭安检/推荐测完啦！可以直接点这个 30 秒免登录问卷填写：
https://kate19960208.github.io/fashion-aesthetic-judge/

或者直接在这里回我 5 个极简问题，我帮你整理：
1. 你用的工具？（Muse网页 / Muse连微信 / Claude / Codex / 豆包或ChatGPT）
2. 审美准度打几分？（1–5 分）
3. 审翻车图时：是一针见血，还是仍在彩虹屁放水？
4. 审好看图 / 推荐方案时：有没有误杀好穿搭，或混进一眼丑的方案？
5. 最想吐槽或希望加的一条规则是什么？（一句话就行）
```

---

## 第二步：根据回复自动生成「本地记录 + 一键传 GitHub 问卷链接」

收到测试者回复后，Agent 执行 3 件事：
1. **本地留档（若宿主支持写文件）**：追加写入 `feedback/test_log.md`（受 `.gitignore` 隔离，不上传隐私）；
2. **生成一键预填 GitHub 问卷链接（核心！）**：
   - 将问卷结果拼成简短纯文本，对 `title` 和 `body` 做标准 URL 编码，拼出以下链接（点击后在 GitHub 网页里自动填好标题和正文，测试者只需点一下绿色 `Submit new issue` 即上传成功）：
   - **标准表单直达链接（手动点选填表）**：
     `https://github.com/kate19960208/fashion-aesthetic-judge/issues/new?template=tester-feedback.yml`
   - **已帮填好内容的直传链接格式（推荐！Agent 自动替换 URL 编码内容）**：
     `https://github.com/kate19960208/fashion-aesthetic-judge/issues/new?labels=tester-feedback&title=<URL编码:[测试反馈] 场景-身型-X分>&body=<URL编码后的脱敏问卷正文>`
   - **若测试者环境已安装并登录 `gh` CLI**：额外附一条可直接运行的命令：
     ```bash
     gh issue create --repo kate19960208/fashion-aesthetic-judge --label "tester-feedback" --title "[测试反馈] ..." --body "..."
     ```
3. **兜底 3 行脱敏微信回执（给没有 GitHub 账号的朋友 2 秒复制发作者）**：

```text
【内测回执（无隐私图）】
- 工具/模式/身型场景：Muse连微信｜单图审片｜156cm A型梨形·职场通勤
- AI安检结果：🔴 60分（触发 R01、R08）｜测试者准度评分：5/5
- 真实吐槽/建议：一针见血指出了卡胯和薄料贴腿，一招微调很实用，希望再细化一下鞋型建议。
```
