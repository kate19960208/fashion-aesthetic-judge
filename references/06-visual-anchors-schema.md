# 06 · 本地正反例视觉锚点对照库规范（男女严格隔离 + 隐私边界）

多模态视觉模型做**“参照对比（A 图 vs B 图差在哪两步）”**的审美准确度，远高于凭空打绝对分。本文件规范如何在本机安全自建男女分库视觉锚点图库。

---

## 一、版权、隐私与盲测隔离铁律

- 本仓库公开分发包**严禁内置任何第三方真人穿搭照或书籍扫描图**。
- 所有本地图片必须且只能存放在已被 `.gitignore` 严格排除的目录：`references/visual_anchors_local/`（原位绝不迁移）。
- **盲测严禁重叠**：存放在 `references/visual_anchors_local/` 的对照图**绝对禁止同时出现在 `evals/local_images/` 正式盲测集中**，防止评测泄漏退化为记忆考试。
- 自媒体公开演示仅可使用：本人实拍对比图、已获明确授权素材、或合规示意图。

---

## 二、男女分库索引配置（每桶 2 正 + 2 反，强制先按 `gender` 过滤）

在 `references/visual_anchors_local/` 下建立 `index.json`：
- **强制性别隔离**：检索时**第一步必须按 `anchor.gender == current_branch` 过滤**，再匹配 `scene`、`body_type` 与 `hat_accessory_tags`（男女均有 `A/H/O` 同名身型，严禁跨性别混用！）；
- **旧版兼容**：历史 `1.0` 索引中缺失 `gender` 的记录**只能路由进 `women` 分支**，绝不进入 `men` 分支。

```json
{
  "version": "3.1",
  "anchors": [
    {
      "id": "women-office-pear-pos-01",
      "gender": "women",
      "scene": "office",
      "body_type": "A",
      "hat_accessory_tags": ["no_hat", "structured_tote"],
      "label": "positive_90",
      "file": "references/visual_anchors_local/women_office_pear_pos_01.jpg",
      "score": 90,
      "why": "浅色挺括短上衣提重心 + 深色高腰半宽西装裤离腿留余量 + 尖头低跟鞋无缝衔接 + 3色以内配饰闭环"
    },
    {
      "id": "men-casual-cap-pos-01",
      "gender": "men",
      "scene": "casual",
      "body_type": "H",
      "hat_accessory_tags": ["matte_baseball_cap", "minimal_watch"],
      "label": "positive_90",
      "file": "references/visual_anchors_local/men_casual_cap_pos_01.jpg",
      "score": 88,
      "why": "藏青素色斜纹棒球帽呼应深色外搭 + 浅蓝牛津衬衫叠白T + 卡其直筒裤零堆褶 + 深棕乐福鞋"
    },
    {
      "id": "men-office-fit-neg-01",
      "gender": "men",
      "scene": "office",
      "body_type": "O",
      "hat_accessory_tags": ["chunky_sport_watch"],
      "label": "negative_50",
      "file": "references/visual_anchors_local/men_office_fit_neg_01.jpg",
      "score": 58,
      "primary_redlines": ["M06", "M20"],
      "why": "西装腹部扣位出现明显 X 形拉扯，且厚重运动电子表强塞卡住西装袖口"
    }
  ]
}
```

---

## 三、有本地锚点图时的调用指令

当 `references/visual_anchors_local/index.json` 存在匹配当前 `gender` 的条目时，在阶段 2 打分前增加一步：
1. 仅从**当前分支（`women` 或 `men`）**选取最匹配的 1 张 `positive_90` 与 1 张 `negative_50` 锚点图，与用户图并排对照；
2. 明确回答：**“对比 90 分同性别标杆图，当前穿搭在比例卡点、合身结构、帽饰协调与配色闭环上具体差在哪 1–2 步？对比 50 分反例图，是否踩中同类问题？”**
3. 若本机未放任何匹配当前分支的锚点图，跳过此步，**仅回退执行当前分支对应的 5 份硬规则库**（`women` → `references/01~05`；`men` → `references/men/01~05`）+ `references/common/hats-and-accessories.md`。
