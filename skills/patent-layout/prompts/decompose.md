# 保护型 1+N · 技术分解

起点和案件目录已定。**先分解，不要直接立项、不要先打分、不要批量写交底。**

对照**核心件 + 项目材料**，拆成可指认的层，不编新结构。

| layer | 写什么 |
|-------|--------|
| `principle` | 原理 / 必要特征层（未来核心独权候选） |
| `module` | 可替换模块、局部结构；材料里出现过的替代做法也收进来 |
| `chain` | 上下游：检测、接口、制备、装配、使用方法 |
| `scenario` | 应用场景、工况、产品形态 |

每条必须有 `source`（核心件章节标题或材料路径）。禁止无出处节点。同一独权的下位参数不要拆成独立节点。材料里写过的替代做法（换材料、换结构、省掉某一步）要收进 `module`，下一步突围会用到。

落盘 `outputs/{案件}/fence/decompose.yaml`（示例只示意字段，换成案情，不要照抄）：

```yaml
version: 1
source_disclosure: outputs/快拆滤芯座/快拆滤芯座_20261206090000.md
nodes:
  - id: D1
    layer: principle
    summary: 滤芯插入后由卡扣与导向筋共同定位，到位后轴向压紧密封圈
    source: 第五章 5.1 / 第三章 3.2
  - id: D2
    layer: module
    summary: 卡扣端部设弹性悬臂，插入时让位、到位后回弹
    source: 第三章 3.3
  - id: D3
    layer: module
    summary: 接口改用螺纹旋紧，不用卡扣
    source: 材料 竞品拆解.md 第 2 节
  - id: D4
    layer: chain
    summary: 座体内设磁环与霍尔元件，检测滤芯是否插到位
    source: 第六章 实施例 2
  - id: D5
    layer: scenario
    summary: 适配多种滤芯接口的转接座
    source: 材料 产品规划.md
```

校验：

```bash
python skills/patent-layout/tools/check_layout.py --decompose outputs/{案件}/fence/decompose.yaml
```

成功须见 `LAYOUT_OK:decompose`。然后 **`Read` `design_around.md`**。
