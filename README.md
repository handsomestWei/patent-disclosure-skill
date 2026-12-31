<div align="center">

# 中国专利.skill

> 专利点挖掘、交底书（发明/实用/外观）与申请文件编写；保护型 1+N 专利布局；专利蒸馏；按图或权要等多条件检索；通俗解读专利和地图探索；审查政策解读；辅助审查答复。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Playwright](https://img.shields.io/badge/Playwright-mermaid%20%2B%20CNIPA-2EAD33.svg)](https://playwright.dev/)
[![AgentSkills](https://img.shields.io/badge/AgentSkills-Standard-green)](https://agentskills.io)

<br>

有设计文档和代码，但**专利点还没梳**？交底书要**框图 + 可改 Word**？<br>
定稿后还要**多轮补材料、纠错**并留下修改追溯？<br>
公开专利晦涩难懂，想**快速看懂权要与落地语境**？

[初衷](#初衷) · [赞助商](#赞助商--sponsor) · [运行效果](#运行效果) · [子技能列表](#子技能列表) · [支持作者](#支持作者) · [参考文档](#参考文档) · [安装说明](INSTALL.md) · [技能入口](SKILL.md)

</div>

---

<div align="center">
<table>
<tr>
<td align="center" valign="top">
<a href="https://trendshift.io/repositories/27417"><img src="docs/badges/trendshift.png" alt="GitHub Trending #6" width="250" height="55" /></a><br>
<sub>First reaching #6 on Aug 30, 2026</sub>
</td>
<td align="center" valign="top">
<a href="https://trendshift.io/repositories/27417#achievements"><img src="docs/badges/trendshift-python-weekly.png" alt="Trendshift Python #11 Repository Of The Week" width="250" height="55" /></a><br>
<sub>First achieved in Week 36, 2026 for Python</sub>
</td>
</tr>
</table>
</div>

---

## 初衷

### 专利交底书编写

> **做了多年核心研发，专利发明人那一栏从没写过我的名字。**

代码是自己敲的，方案是自己扛的，轮到交底书却卡在「专利点怎么挖、查新怎么写、框图和 Word 怎么一次交得出去」。本技能把这一环打通：覆盖发明 / 实用新型 / 外观设计，结构图与外观图都能读懂、写进交底；从项目材料梳出可申请的点，查新、脱敏、成文、迭代另存——让真正干活的人，也能把技术贡献写进可交付的交底书里。

### 专利通俗解读

> **不止一篇。**

公开专利常把阅读门槛抬得很高：权要绕、术语密、落地语境散落在说明书与附图里。本技能把单篇读成通俗笔记与图谱，并入库 Obsidian；依托双链、图谱、插件与 Bases 等生态，陆续解读的专利可以沉淀成**只属于自己的私有专利知识库**——权要、术语、线索与附图彼此勾连，越读越厚。再叠上 [Obsidian CLI](https://help.obsidian.md/cli) 与库内外连接能力，检索、批处理、和外部工具接力都更容易：从单篇通俗笔记，走向可检索、可关联、可继续生长的个人专利情报层，把沉睡在 PDF 里的技术细节重新点亮。库厚了之后，还能在这层之上做**专利比对、挖掘与分析**——同族对照、技术路线梳理、差异点扫描，把「读懂」推进到「用起来」。

---

## DeepSeek Harness（DSH）

如需在 DSH 中直接安装，可使用社区维护的技能插件 [dsh-patent-disclosure-skill](https://github.com/cq19284/dsh-patent-disclosure-skill)：它把本仓库的完整技能注册为 DSH bundle，安装后直接对话即可触发，无需手工复制到 `~/.dsh/skills`。

- **DSH Desktop**：在 **插件 → 添加插件** 中填入 `https://github.com/cq19284/dsh-patent-disclosure-skill`。
- **命令行管理的 profile**：`dsh plugin --profile <profile> add github:cq19284/dsh-patent-disclosure-skill`。
- Python、Playwright 与可选工具仍需按 [安装说明](INSTALL.md) 配置。

插件固定上游快照并单独发版，因此本仓库更新后不会自动同步；实际包含的上游版本以插件仓库的 `UPSTREAM.json` 和 Release 说明为准。

---

## 赞助商 / Sponsor

<table width="100%" border="1" cellpadding="12" cellspacing="0">
<tr>
<td width="28%" valign="middle" align="center">
<a href="https://www.anyfeedapi.com/zh/integrations/patent-disclosure-skill?utm_source=github&amp;utm_medium=readme&amp;utm_campaign=patent-disclosure-skill&amp;utm_content=sponsor_banner">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/sponsors/anyfeedapi-sponsor-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/sponsors/anyfeedapi-sponsor-light.png" />
    <img src="docs/sponsors/anyfeedapi-sponsor-light.png" alt="AnyFeedAPI - Global Patent MCP &amp; API" height="80" />
  </picture>
</a>
</td>
<td valign="middle">
<b>AnyFeedAPI · 全球专利数据 MCP &amp; REST API</b><br>
替代易被限流的公开站逐页抓取。一键接入标准化专利 MCP，交底查新、权利要求、全文同族与法律状态在对话中直接拉取；新客赠 500 积分，失败自动退回、不扣积分。<br>
立即接入 · <a href="https://www.anyfeedapi.com/zh/integrations/patent-disclosure-skill?utm_source=github&amp;utm_medium=readme&amp;utm_campaign=patent-disclosure-skill&amp;utm_content=sponsor_banner">www.anyfeedapi.com</a>
</td>
</tr>
<tr>
<td width="28%" valign="middle" align="center">
<a href="mailto:handsomestWei@hotmail.com"><img src="docs/sponsors/slot.jpg" alt="Sponsorship slot open" height="80" /></a>
</td>
<td valign="middle">
<b>Sponsorship slot · Open</b><br>
Shown on this GitHub README: logo, short intro, and official link.<br>
Discuss this slot · <a href="mailto:handsomestWei@hotmail.com">handsomestWei@hotmail.com</a>
</td>
</tr>
<tr>
<td width="28%" valign="middle" align="center">
<a href="mailto:handsomestWei@hotmail.com"><img src="docs/sponsors/slot.jpg" alt="Sponsorship slot open" height="80" /></a>
</td>
<td valign="middle">
<b>Sponsorship slot · Open</b><br>
Shown on this GitHub README: logo, short intro, and official link.<br>
Discuss this slot · <a href="mailto:handsomestWei@hotmail.com">handsomestWei@hotmail.com</a>
</td>
</tr>
</table>

---

## 运行效果

### 专利交底书编写

<table width="100%" border="1" cellpadding="12" cellspacing="0">
<tr>
<th width="50%" align="center">初版生成<br><sub>首次落盘交付</sub></th>
<th width="50%" align="center">迭代更新<br><sub>多版本并存 + 对话记录</sub></th>
</tr>
<tr>
<td width="50%" valign="top" align="center">
<img src="docs/效果例-初版生成.jpg" alt="初版生成：outputs 目录下的时间戳交底书、mermaid 图目录等" width="100%" />
</td>
<td width="50%" valign="top" align="center">
<img src="docs/效果例-迭代更新.jpg" alt="迭代更新：新时间戳文件与交底书修订对话记录" width="100%" />
</td>
</tr>
</table>

### 实用新型 / 外观 · 看图与出图

<table width="100%" border="1" cellpadding="12" cellspacing="0">
<tr>
<th width="33%" align="center">外观线稿<br><sub>从产品图自动提炼造型轮廓</sub></th>
<th width="33%" align="center">实用新型线稿<br><sub>从结构图自动生成轮廓与部件序号引出</sub></th>
<th width="34%" align="center">CAD 三维模型投影<br><sub>从工程模型自动提取等轴测等多视角</sub></th>
</tr>
<tr>
<td width="33%" valign="top" align="center">
<img src="docs/效果例-外观专利线稿.png" alt="外观辅助线稿：产品造型黑白线稿示意" width="100%" />
</td>
<td width="33%" valign="top" align="center">
<img src="docs/效果例-实用新型专利线稿含部件序号引出线.png" alt="实用新型辅助线稿：结构线稿与部件序号引出线" width="100%" />
</td>
<td width="34%" valign="top" align="center">
<img src="docs/效果例-cad提取等轴测投影图.png" alt="CAD 三维模型等轴测投影：从工程模型自动提取多视角示意" width="100%" />
</td>
</tr>
</table>

### 专利通俗解读 · 地图探索

<table width="100%" border="1" cellpadding="12" cellspacing="0">
<tr>
<th width="33%" align="center">Obsidian 关系图<br><sub>知识图谱与多色节点</sub></th>
<th width="33%" align="center">解读 Canvas<br><sub>叙事故事线 · 术语 · 公开线索</sub></th>
<th width="34%" align="center">专利地图<br><sub>地形沙盘 · 四象限 · 引证网络 · 功效矩阵</sub></th>
</tr>
<tr>
<td width="33%" valign="top" align="center">
<img src="docs/效果例-obs图谱.jpg" alt="Obsidian 关系图：解读笔记、术语与 Canvas 知识图谱" width="100%" />
</td>
<td width="33%" valign="top" align="center">
<img src="docs/效果例-解读.jpg" alt="专利解读 Canvas：叙事、权要、术语与公开线索图谱" width="100%" />
</td>
<td width="34%" valign="top" align="center">
<img src="docs/效果例-专利地图.jpg" alt="专利地图：语义地形沙盘、领域导航与山峰清单" width="100%" />
</td>
</tr>
</table>

### 复杂关系可视化 · 专利布局 · 权利对照 · 政策简报

<table width="100%" border="1" cellpadding="12" cellspacing="0">
<tr>
<th width="33%" align="center">专利布局<br><sub>1+N 保护圈 · 绕行与分件</sub></th>
<th width="33%" align="center">权利对照<br><sub>权要逐格对照对比文件</sub></th>
<th width="34%" align="center">政策简报<br><sub>施行日历 · 交底与申请影响</sub></th>
</tr>
<tr>
<td width="33%" valign="top" align="center">
<img src="docs/效果例-专利布局.jpg" alt="专利布局示例：折臂台灯悬停关节的 1+N 保护圈与绕行路线" width="100%" />
</td>
<td width="33%" valign="top" align="center">
<img src="docs/效果例-权利对照.jpg" alt="权利要求对照表示例：持续血糖监测器植入装置与对比文件逐格对照" width="100%" />
</td>
<td width="34%" valign="top" align="center">
<img src="docs/效果例-政策简报.jpg" alt="政策简报：审查指南施行时间轴与需要关注的交底影响" width="100%" />
</td>
</tr>
</table>

### 按需接入 · 专利库 · 生图 · 领域知识

<table width="100%" border="1" cellpadding="12" cellspacing="0">
<tr>
<th width="16%" align="left">能力</th>
<th width="42%" align="left">技能内置</th>
<th width="42%" align="left">扩展点</th>
</tr>
<tr>
<td valign="top">交底查新</td>
<td valign="top">国知局公布站一词一页，必要时补 Google Patents，不用另配账号。官网和谷歌线路不稳，公布站也容易被拦，摘要和全文经常拿不全。</td>
<td valign="top">对话时指定外部专利 MCP 即可，检索、摘要、权利要求改走该库。比爬官网更稳，字段也更全。</td>
</tr>
<tr>
<td valign="top">生图</td>
<td valign="top">用当前对话模型出线稿，件号仍本地叠标，开箱能画。效果随该模型的生图能力起伏，轮廓容易糊、走样。</td>
<td valign="top">对话时指定外部生图 MCP 或接口即可。可换更合适的生图工具，线稿往往更干净。</td>
</tr>
<tr>
<td valign="top">发明公式</td>
<td valign="top">材料里的公式优先照录，缺式时用仓库通用范式起草，没有领域库也能补。范式偏通用，难贴产线或学科专用写法。</td>
<td valign="top">可外挂本领域公式范式，覆盖或追加仓库里的通用菜单。补写的式子更接近本行业习惯。说明见 <a href="skills/patent-disclosure/references/formulas/README.md">formulas/README.md</a>。</td>
</tr>
<tr>
<td valign="top">布局立项评分</td>
<td valign="top">默认用 GB/T 42748 三维加围栏可行性表，立项后做弱校验。口径固定，不便改成另一套评分门槛。</td>
<td valign="top">可整表替换立项评分表，按另一套口径打分。说明见 <a href="skills/patent-layout/references/scorecards/README.md">scorecards/README.md</a>。</td>
</tr>
</table>

---

## 子技能列表

<!-- GitHub 会丢掉 colgroup / style。技能/名称/详情 nowrap 防竖排；触发可换行，避免把能力挤窄导致行过高。 -->
<table width="100%">
<thead>
<tr>
<th align="left" nowrap width="1%">技能</th>
<th align="left" nowrap width="1%">名称</th>
<th align="left">能力</th>
<th align="left">触发</th>
<th align="left" nowrap width="1%">详情</th>
</tr>
</thead>
<tbody>
<tr>
<td nowrap width="1%"><a href="skills/patent-disclosure/README.md">patent-disclosure</a></td>
<td nowrap width="1%">交底书编写</td>
<td>不会写专利也没关系：材料丢进来，挖出真正能保护的点、查一圈在先技术，直接变成能交差的交底书（发明 / 实用新型 / 外观）。有现成专利当范文，可先蒸馏再照着写</td>
<td>「交底书」</td>
<td nowrap width="1%"><a href="skills/patent-disclosure/README.md">详情</a></td>
</tr>
<tr>
<td nowrap width="1%"><a href="skills/patent-layout/README.md">patent-layout</a></td>
<td nowrap width="1%">专利布局</td>
<td>护自己的核心：1 件核心 + N 件外围。分解、突围、功效矩阵、立项，出一份可确认的单文件页面；确认后再分件写交底。交底 Word、申请文件或已公开专利都能当起点</td>
<td>「专利布局」· 「专利围栏」· 「族树」</td>
<td nowrap width="1%"><a href="skills/patent-layout/README.md">详情</a></td>
</tr>
<tr>
<td nowrap width="1%"><a href="skills/patent-application/README.md">patent-application</a></td>
<td nowrap width="1%">申请文件</td>
<td>已有交底，改成权要、说明书、摘要和附图；有现成专利当范文，可跟着蒸馏出的文风和思路写。说不清的写入问题清单，不挡住整套文件</td>
<td>「申请文件」· 「申请底稿」</td>
<td nowrap width="1%"><a href="skills/patent-application/README.md">详情</a></td>
</tr>
<tr>
<td nowrap width="1%"><a href="skills/patent-docket/README.md">patent-docket</a></td>
<td nowrap width="1%">案卷会稿</td>
<td>角色扮演交底工程师 vs 专利代理师：自主多轮规划工作流，材料一丢就出交底和申请，缺事实就问、绝不瞎编</td>
<td>「交底申请一起做」· 「从零出交底和申请」</td>
<td nowrap width="1%"><a href="skills/patent-docket/README.md">详情</a></td>
</tr>
<tr>
<td nowrap width="1%"><a href="skills/patent-distill/README.md">patent-distill</a></td>
<td nowrap width="1%">专利蒸馏</td>
<td>从已有专利里合并文风，并按案件学习权要怎么选的思路</td>
<td>「专利蒸馏」· 「蒸文风」· 「蒸思路」</td>
<td nowrap width="1%"><a href="skills/patent-distill/README.md">详情</a></td>
</tr>
<tr>
<td nowrap width="1%"><a href="skills/patent-reader/README.md">patent-reader</a></td>
<td nowrap width="1%">通俗解读</td>
<td>专利全文读不下去：公开号（中国或海外）或 PDF 丢进来，换成普通人能看懂的笔记和图谱；推进 Obsidian 后能串起多件专利关联</td>
<td>「读专利」</td>
<td nowrap width="1%"><a href="skills/patent-reader/README.md">详情</a></td>
</tr>
<tr>
<td nowrap width="1%"><a href="skills/patent-map/README.md">patent-map</a></td>
<td nowrap width="1%">专利地图</td>
<td>解读入库攒下来的案子摊开成图：语义地形、申请人四象限、同族引证网络、技术功效矩阵、仪表盘；本地私有化运行，浏览器打开即可</td>
<td>「专利地图」· 「案例地图」</td>
<td nowrap width="1%"><a href="skills/patent-map/README.md">详情</a></td>
</tr>
<tr>
<td nowrap width="1%"><a href="skills/patent-oa/README.md">patent-oa</a></td>
<td nowrap width="1%">审查答复辅助</td>
<td>审查意见别对着发懵：拆条款问答、起草答复稿；可把历史案脱敏进库，对照旧打法辅助答复</td>
<td>「审查答复」· 「审查意见」</td>
<td nowrap width="1%"><a href="skills/patent-oa/README.md">详情</a></td>
</tr>
<tr>
<td nowrap width="1%"><a href="skills/patent-chart/README.md">patent-chart</a></td>
<td nowrap width="1%">权利要求对照表</td>
<td>把独权拆成特征格，和对比文件 / 产品 / 标准逐格填证据与强弱；主交付 Excel，不构成法律意见</td>
<td>「对照表」· 「claim chart」</td>
<td nowrap width="1%"><a href="skills/patent-chart/README.md">详情</a></td>
</tr>
<tr>
<td nowrap width="1%"><a href="skills/patent-search/README.md">patent-search</a></td>
<td nowrap width="1%">著录检索</td>
<td>人名、公司、分类号照查；更能扔一张产品图或一段权要，倒推出检索式去翻公布公告；点名海外时查美欧日韩等海外专利</td>
<td>「著录检索」· 「海外检索」</td>
<td nowrap width="1%"><a href="skills/patent-search/README.md">详情</a></td>
</tr>
<tr>
<td nowrap width="1%"><a href="skills/patent-exam-policy/README.md">patent-exam-policy</a></td>
<td nowrap width="1%">政策简报</td>
<td>对照国知局官网近期政策消息出人话简报，分析技能里哪些交底技巧、申请书式可能过时，审查口径一变就能跟上</td>
<td>「政策简报」· 「政策雷达」</td>
<td nowrap width="1%"><a href="skills/patent-exam-policy/README.md">详情</a></td>
</tr>
</tbody>
</table>

---

## 支持作者

用爱发电维护不易，如果这个Skill对您有帮助，可以请我喝杯咖啡☕随缘支持，感谢感谢🙏🙏

<table width="70%" border="1" cellpadding="12" cellspacing="0">
<tr>
<th width="40%" align="center">随缘支持</th>
<th width="60%" align="center">Star History</th>
</tr>
<tr>
<td width="40%" valign="middle" align="center">
<img src="docs/thanks.jpg" alt="随缘支持" width="200" />
</td>
<td width="60%" valign="middle" align="center">
<img alt="Star History Chart" src="https://raw.githubusercontent.com/handsomestWei/patent-disclosure-skill/star-history/star-history.svg" width="100%" />
</td>
</tr>
</table>

---

## 参考文档

- [技能入口与 Agent 流程](SKILL.md)（交底 / 专利布局 / 申请文件 / 案卷会稿 / 著录检索 / 解读 / 政策简报 / 审查答复）
- [详细安装说明](INSTALL.md)
- [Obsidian 安装与可选社区插件（Windows）](skills/patent-reader/docs/obsidian-setup-guide.md)

---

<div align="center">

MIT License © [handsomestWei](https://github.com/handsomestWei/)

</div>
