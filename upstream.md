# 上游

## cloudflare/security-audit-skill

- 地址：https://github.com/cloudflare/security-audit-skill
- license：**unknown**（雷达 `meta.license` 记 unknown，`description` 也是空，条目靠 trending 抓取推断）
- 借鉴了什么：整套做法的支点 —— 审计不能以「交一篇报告」收尾，每一步都得产出机器能复核的结论，
  人只读结论不读散文。
- 因 license 不明，**只重写思路，没搬代码**。本目录不含上游任何文件，也不附它的 LICENSE。

## 差异

| 上游 | 这里 |
|---|---|
| 可复核性锁在自家多阶段审计流程 | 对任意 Markdown 报告都能跑的外挂 |
| 判据绑 Cloudflare 自家栈 | 判据是通用的退出码 / 输出期望 / 产物存在性 |
| 依赖 agent 自觉逐步留痕 | 报告写完再审计，缺证据当场报 C103 |
| 没有覆盖率概念 | 覆盖率 = 全部证据重放干净的结论占比，可进 CI 阈值 |

## 其它参考（未借代码）

- 本仓 2026-12-09 的 `doneproof`：它给产物盖哈希章，防盖完再改。这里管报告，不碰产物哈希，
  两者正交 —— 报告里引用 doneproof 的印章文件是合法证据。
