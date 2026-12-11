# claim-replay

「审完了」最省的写法是交一篇报告。报告里全是加粗结论，一条命令都没有，读者想验就得自己重敲一遍 ——
多数时候没人敲，于是结论靠信任流通。

这块给报告加一层硬约束：**每条结论必须挂一条能重放的命令**，审计时逐条真跑，把声明的退出码和
真实退出码对上。对不上就是撒谎，不是笔误。

## 做什么

报告按固定写法标结论和证据：

```markdown
## 失败路径

- [claim C1] 缺 retry 时超时任务会永久失败
  evidence: `python probe.py fail` exit=1 expect=boom
  artifact: probe.py
```

`python claim_replay.py audit report.md` 会：

1. 扫出所有 `- [claim <id>]`，每条的 evidence 命令拿去真跑（工作目录就是报告所在目录）
2. 比对 `exit=N` 与实际退出码，比对 `expect=...` 与输出
3. 检查 `artifact:` 指向的产物是否真在
4. 数出覆盖率 = 全部证据都重放干净的结论数 / 结论总数

判定码固定，一条一个码：

| 码 | 判什么 |
|---|---|
| `C101` | 声明的退出码和实际不符（核心一条） |
| `C102` | `expect` 的字串在输出里找不到 |
| `C103` | 结论没挂 evidence，纯嘴 |
| `C104` | `artifact:` 指的产物不存在 |
| `C105` | 整节只有散文、0 条 claim |
| `C106` | 结论短于 6 字，等于没结论 |
| `C107` | 命令超时 |
| `C108` | 命令首词不在白名单（默认 python/bash/node/git/ls/cat 等，`--allow` 可加） |
| `C109` | claim id 重复或非法 |
| `C110` | evidence 行缺反引号命令或 `exit=N` |
| `C111` | evidence 行没有归属的 claim |

退出码 0 全绿 / 1 有问题 / 2 参数或文件读不了。任何一条 findings 就判 `fail`，不给「部分通过」。

几个刻意的取舍：

- **`exit=N` 必填**。只写命令不写期望，等于让人再猜一遍跑成什么样。
- **白名单挡网络**。默认命令集里没有 `curl`，报告里写了也不会偷偷联网；要跑就 `--allow curl` 显式开。
- **`--no-run` 保底**。离线或赶时间时只做静态检查（C103/C105/C106/C109/C110/C111 照报），
  执行类判定（C101/C102/C107）跳过，输出末尾标 `(未执行)`，不假装验过。
- **覆盖率不受 findings 影响地照算**。它只服务一个用途：看这篇报告有几成是能验的。

## 怎么跑

Python 3.8+，零依赖。

```bash
python -m unittest discover -s . -t .        # 22 例，全部 unittest
python claim_replay.py audit fixtures/good.md          # pass，退出码 0
python claim_replay.py audit fixtures/exit-lie.md      # C101，退出码 1
python claim_replay.py audit fixtures/slow.md --timeout 0.5  # C107
python claim_replay.py audit report.md --no-run --json
```

`fixtures/` 里 `probe.py` 是探针，剩下的每个 `.md` 对准一条码（`good.md` 全绿做反向对照）。

接 CI 就把 `--json` 输出当工件留下，判 `verdict == pass` 收工。

和产物盖章那一类工具的分工：那类管「产物盖完章有没有被改」，这块管「报告里每句话有没有人认领」。
两者可以叠，报告里引用盖章记录是完全合法的证据。

## 上游

`cloudflare/security-audit-skill` —— 借鉴它整套设计的支点：审计不能交散文，每步都得留机器能复核的结论。
代码没搬（上游 `meta.license` 记的是 unknown，只能重写思路）。

它把可复核性锁在自家的多阶段审计流程和 Cloudflare 栈里；这块把同一支点提到**任意 Markdown 报告**上，
并真的逐条重放，声明的退出码和实际对不上就当场翻。详见 `upstream.md`。

## 许可

本目录原创部分 MIT，见 `LICENSE`。未搬运上游代码，故不附上游 LICENSE。

## 原创

上游只在自己的审计流程里要求「可机器复核」，判据绑着 Cloudflare 栈和它那套步骤；这里把同一要求抽成
对任何报告都能跑的外挂：claim/evidence 语法、退出码与期望比对、产物存在性、覆盖率、白名单防联网、
`--no-run` 降级，一次重放全给结论。
