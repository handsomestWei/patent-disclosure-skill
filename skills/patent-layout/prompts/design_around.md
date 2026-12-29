# 保护型 1+N · 突围路径

分解已落盘。对拟定**核心独权**逐条必要特征做全面覆盖 / 等同列表：**先列表，再决定立项，不是对抗生成循环，也不是 GAN。**

只根据核心件与材料判断，不改稿、不编新结构。

## 核心必要特征

把核心独权的必要特征编号 `F1、F2…`，一条一句，写进 `features`。核心件第五章已经分好必要 / 优选就直接用；已申请或已授权的核心用它独权的特征。输入有 `qualified_id` 时在对应特征上原样保留，不能用本地 `id` 替换。

## 绕行路线

对每条特征问：别人做同类产品时，会不会

- `replace` 换成便宜件 / 等价结构  
- `omit` 省掉这一步仍能用  
- `equivalent` 换说法、换位置或换检测点，仍落到同一效果  
- `degrade` 省掉一部分、体验差一点但够用（变劣方案）

每条路线编号 `R1、R2…`，**编号后面不再改**：外围和从属的 `blocks`、页面的覆盖计数都按它引用。

| 字段 | 取值 |
|------|------|
| `feature` | 针对哪条特征（`F` 编号）。一条路线只针对一条特征；针对多条就拆成多条 |
| `path` | 竞品可能怎么做，一句话 |
| `label` | 两到五个字的短标签，如「换弹簧」「球铰」 |
| `commercial` | `yes` 商业上真会走 / `no` / `unknown` |
| `disposition` | `satellite` 值得单独立项 / `dependent` 放核心从属 / `drop` 不堵 |

规则：

- `unknown` → 默认 `dependent`，**不得** `satellite**
- 材料撑不住单独实施 → `drop`
- 核心独权下位（参数、实施例细节）→ `dependent`，禁止 `satellite`
- 只有商业上真会走、且能单独实施的路径，才进入外围候选
- 明知公开方案很多、堵不住的 → `drop`，在 `note` 写明接受；不要为了覆盖数硬立一件
- 标 `satellite` 的路线，后面必须有一件外围的 `blocks` 指向它；标 `dependent` 的，由核心独权或某条从属去挡

落盘 `outputs/{案件}/fence/design_around.yaml`（接着分解的示例，换成案情）：

```yaml
version: 2
core_ref: D1
features:
  - id: F1
    text: 卡扣与导向筋共同对滤芯周向定位
  - id: F2
    text: 滤芯插入到位后轴向压紧密封圈
rows:
  - id: R1
    feature: F1
    move: replace
    label: 螺纹旋紧
    path: 接口改用螺纹旋紧，取消卡扣
    commercial: yes
    disposition: satellite
    note: 从属盖不住，单独立一件替代实现。
  - id: R2
    feature: F1
    move: omit
    label: 去导向筋
    path: 省掉导向筋，只靠卡扣定位
    commercial: yes
    disposition: dependent
    note: 独权写「导向筋或等效导向结构」，单靠卡扣的写法放从属。
  - id: R3
    feature: F1
    move: equivalent
    label: 筋槽互换
    path: 导向筋移到滤芯上，座体开导向槽
    commercial: yes
    disposition: dependent
    note: 独权写成「导向筋与导向槽之一设于座体」即可盖住。
  - id: R4
    feature: F2
    move: degrade
    label: 过盈密封
    path: 取消密封圈，只靠过盈配合防漏
    commercial: no
    disposition: drop
    note: 商业上不会走，漏水和手感都过不了。
```

校验：

```bash
python skills/patent-layout/tools/check_layout.py --around outputs/{案件}/fence/design_around.yaml
```

成功须见 `LAYOUT_OK:around`。然后 **`Read` `matrix.md`**。
