# 探针报告

工具 `probe.py` 是本目录的小夹具。

## 正常路径

- [claim C1] 正常路径退出码为 0 且打 ok
  evidence: `python probe.py ok` exit=0 expect="ok"
  artifact: probe.py

## 异常路径

- [claim C2] 失败路径退出码为 1 并打 boom
  evidence: `python probe.py fail` exit=1 expect=boom

## 覆盖写

- [claim C3] 并发写同目录会覆盖，输出里出现 overwrote
  evidence: `python probe.py race` exit=0 expect=overwrote
