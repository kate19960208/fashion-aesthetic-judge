# 06 · 本地正反例视觉锚点对照库规范（防侵权与 VLM 相对比对指南）

多模态视觉模型做**“参照对比（A 图 vs B 图差在哪两步）”**的审美准确度，远高于凭空打绝对分。本文件规范如何在本机安全自建视觉锚点图库。

---

## 一、版权与隐私铁律（公开发布 Skill 时必读）

- 本仓库公开分发包**严禁内置任何第三方真人穿搭照（含小红书、INS、抖音博主原图）或书籍扫描图**。
- 所有本地图片必须且只能存放在已被 `.gitignore` 严格排除的目录：`references/visual_anchors_local/`。
- 若需用于自媒体公开演示，请仅使用：**本人实拍对比图、已获明确授权素材、或合规生成的对照示意图**。

---

## 二、推荐的最小高效图库配置（每桶仅需 2 正 + 2 反，轻量不爆上下文）

在 `references/visual_anchors_local/` 下建立 `index.json`（格式如下），按场景与身型检索并只将最匹配的 **1 张 90 分正例 + 1 张 50 分反例** 与用户图片并排送给视觉模型比对：

```json
{
  "version": "1.0",
  "anchors": [
    {
      "id": "office-pear-pos-01",
      "scene": "office",
      "body_type": "A",
      "label": "positive_90",
      "file": "references/visual_anchors_local/office_pear_pos_01.jpg",
      "score": 90,
      "why": "浅色挺括短上衣提重心 + 深色高腰半宽西装裤离腿留余量 + 尖头低跟鞋无缝衔接 + 3色以内配饰闭环"
    },
    {
      "id": "office-pear-neg-01",
      "scene": "office",
      "body_type": "A",
      "label": "negative_50",
      "file": "references/visual_anchors_local/office_pear_neg_01.jpg",
      "score": 55,
      "triggered_redlines": ["R03", "R08"],
      "why": "上衣下摆卡胯最宽处 + 薄软贴身针织裙放大假胯宽与大腿外侧"
    }
  ]
}
```

## 三、有本地锚点图时的调用指令

当 `references/visual_anchors_local/index.json` 存在匹配条目时，在阶段 2 打分前增加一步：
1. 将用户穿搭图与同场景/同身型的 `positive_90` 和 `negative_50` 锚点图并排对照；
2. 明确回答：**“对比 90 分标杆图，当前穿搭在比例卡点、软硬锚点、配色闭环上具体差在哪 1–2 步？对比 50 分反例图，是否踩中了同类毛病？”**
3. 若本机未放任何锚点图，跳过此步，直接严格执行 `01`–`05` 硬规则库。
