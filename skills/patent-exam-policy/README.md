# 专利政策简报

对照国知局近期口径，输出政策解读报告，说明对交底写法的影响，并提示申请书式（权要 / 附图 / 摘要 / 外观视图）；默认不改技能。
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
<tr><td nowrap width="1%"><strong>政策简报</strong></td><td>对照国知局等官网近期口径，整理观点和原文链接；含对交底写法、对申请文件写法（只说明）；默认 <code>outputs/exam-policy/POLICY-*.html</code>（主交付）+ JSON/MD，<strong>不改技能</strong></td></tr>
<tr><td nowrap width="1%"><strong>可选技能进化</strong></td><td>只有另说「按简报改交底技能」时，才作为旁路改交底包提示词；<strong>不改</strong>申请包</td></tr>
</tbody>
</table>

用法：「政策简报」：对照国知局口径，看交底写法/本稿，并提示申请书式；默认不改技能。联网采集 → `outputs/exam-policy/POLICY-*.html`（主交付）+ `.json` + `.md`。
