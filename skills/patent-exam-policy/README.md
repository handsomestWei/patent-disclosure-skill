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
<tr><td nowrap width="1%"><strong>单条核查</strong></td><td>在已有官方快照中核对一段原文或日期，直接答复，不必先抓全窗口或生成简报。</td></tr>
<tr><td nowrap width="1%"><strong>政策简报</strong></td><td>对照国知局等官网近期口径，整理观点和原文链接；含对交底写法、对申请文件写法（只说明）；默认 <code>outputs/exam-policy/POLICY-*.html</code>（主交付）+ JSON/MD，<strong>不改技能</strong></td></tr>
<tr><td nowrap width="1%"><strong>可选技能进化</strong></td><td>只有另说「按简报改交底技能」时，才作为旁路改交底包提示词；<strong>不改</strong>申请包</td></tr>
</tbody>
</table>

例如：「只核对第 84 号令的施行日」或「做一份近 12 个月的政策简报」。先用 [check_fetch.py](tools/README.md) 离线检查已有 FETCH，再按缺口补查。过期、覆盖不足或涉及现行效力时须补查官方材料，否则明确标为待核。已公布未施行的规则仅提示准备。
