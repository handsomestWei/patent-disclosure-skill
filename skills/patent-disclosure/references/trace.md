# 技术事实引用

复用扫描材料表、候选点和定位稿，不把内部编号写进正式申请。仅登记本次实际核过的关联。发明、实用新型定稿后，将以下结构作为同版 `prior-art` JSON 的 `trace` 字段；不要另开第二个围栏。示例摘要须用本地文件的实际 SHA-256 替换。

```json
{
  "case_id": "belt",
  "version": "20261229150000",
  "disclosure_sha256": "本版交底原始字节摘要",
  "fact": [
    {"id":"F1","text":"距离和外移速度在同一拍均超限才发指令","source_role":"case_material",
     "source":{"file":"inputs/调试记录.md","sha256":"原始记录的字节摘要","line":4,"quote":"两个同时到才发一个上升沿"}}
  ],
  "point": [
    {"id":"F1","text":"用联合门限区分回正与持续偏移","upstream":["belt:fact:20261229150000:F1"]}
  ],
  "difference": [
    {"id":"F2","text":"区别表 F2：在同一采样时刻联合判断距离和外移速度","upstream":["belt:point:20261229150000:F1"]}
  ]
}
```

- `case_id` 用稳定的案件标识，`version` 为交底的 14 位时间戳字符串，无时间戳时用文件主名。标识用字母、数字、汉字及中间的 `-_.`。同一角色内 `F1` 等编号不可重复；跨角色、跨版本用全号，不按尾号推断关联。
- `fact` 的 `source_role` 仅限 `case_material`、`inventor_supplement`。材料路径相对交底目录，仅引用获准留存的本案原件或核过的摘录。MD/TXT/CSV 按物理行，DOCX 按正文段落（含表格），从 1 计数；`quote` 须连续。用本地 `Get-FileHash -Algorithm SHA256` 或 `sha256sum` 计算文件摘要，写小写十六进制。没有原件或未经确认不得自行填充。
- `point` 只连 `fact`，`difference` 只连 `point`，可多对多。仅已锁定 D1 时登记区别表中的实际 Fk，沿用原实读等级；没有 D1 则省略 `difference`。不将候选点、差异或测量值自动认定为权要必要特征。
- 材料或交底改变时回查受影响原文，再生成新版本引用。无法核实原始材料时只交代缺口；没有 `trace` 不影响普通交底。
