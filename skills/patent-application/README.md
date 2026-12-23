# 专利申请文件

把已有交底改写成申请文件；须**点名**并给出**交底产出目录**。
<!-- 使用 HTML 表格：避免 GitHub 管道表把左列挤窄 -->
<table>
<colgroup>
<col width="1%">
<col>
</colgroup>
<thead>
<tr><th align="left" nowrap width="1%">能力</th><th align="left">说明</th></tr>
</thead>
<tbody>
<tr><td nowrap width="1%"><strong>专利类型</strong></td><td>发明 / 实用新型出权利要求书、说明书、摘要和黑白附图；外观走外观申请文件</td></tr>
<tr><td nowrap width="1%"><strong>交底材料</strong></td><td>须指定交底产出目录；按类型核对交底书及所需图件。发明、实用新型只按<a href="prompts/material_gate.md">同版查新和公式核验结果</a>使用证据，缺记录时仅写有依据的内容</td></tr>
<tr><td nowrap width="1%"><strong>权利要求</strong></td><td>独权、从属新增限定和组合逐项<a href="references/schemas/application_plan.schema.yaml">追溯来源</a>；提交前核同版交底，提交后核首次提交文件。旧稿重新导出权要 Word 前须补映射</td></tr>
<tr><td nowrap width="1%"><strong>附图图型</strong></td><td>按权要选定剖视/爆炸/流程/框图/多状态，写入产出 <code>figures/figure_plan.yaml</code></td></tr>
<tr><td nowrap width="1%"><strong>问题清单</strong></td><td>内部对照表保留来源和摘录，缺口进入问题清单。溯源错误阻止权要 Word 导出，不妨碍整理其他有据内容</td></tr>
<tr><td nowrap width="1%"><strong>迭代</strong></td><td>已有产出上改稿则另存新时间戳目录</td></tr>
<tr><td nowrap width="1%"><strong>蒸馏参考</strong></td><td>点名蒸馏档，或说「参考某几份专利的写法」时，读取文风与权要切法辅助撰写；和本案不合的条目跳过，交付时说明用了哪些</td></tr>
<tr><td nowrap width="1%"><strong>分案核对页</strong></td><td>写完 <code>分案核对稿.md</code> 后出单文件 HTML，给人看切开过程与特征落点。写作仍读 Markdown；四件套与问题清单不另出 HTML</td></tr>
</tbody>
</table>

使用示例：「申请文件，交底在 outputs/…」——指向已交付的 `outputs/{案件标识}/`材料目录。

发明分案示例「按母案原始提交文件核对三件分案，先写分案一」。先按[分案流程](prompts/divisional.md)核对原始支持和案件边界，材料齐备时再用分案一的交底目录出四件套。
