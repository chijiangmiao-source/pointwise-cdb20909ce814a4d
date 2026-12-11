# 双机曝光单记录库

从库根目录运行 `python3 -m exposure.demo` 查看排程员读到的曝光单。加 `--check` 可将读回偏差转成失败退出码。完整回归为 `python3 -m unittest discover -s tests -v`。运行清单中的 setup、verify、demo 都使用参数数组。需要可写的临时目录和支持 SIGKILL 的 Python 3 环境。

`Station.create(directory, site, durations)` 为一个新目录装入底稿。两台机器分别取站号 0、1，装入相同底稿，每台同时只有一个打开的 Station 实例。`Station(directory)` 接班。`insert(gap, ms)` 在下标 gap 的段之前插入，gap 等于段数时追加。`remove(start, count)` 从 start 起撤下正数个段，整段范围须存在。非法编辑抛 ValueError。成功返回本笔可直接交给对机 receive 的 bytes。回执丢失后可用 `ticket(n)` 取回本站第 n 笔已签原件，流水从1起。`snapshot()` 返回带 durations_ms 元组和 total_ms 的固定读点。`compact()` 整理本站记录盘。

例如两机底稿均为 [10,20]，甲签 `insert(1,7)`，乙收到后读 [10,7,20] 共37毫秒。乙再签 `remove(0,2)` 送甲，两机均读 [20]。站间只交传入 receive 的完整字节串。

`Station(directory, hook=callback)` 可接现场观测仪。回调收到 `table.half` 时，整理输出的首个4096字节页已同步前2048字节。`wal.half` 表示本笔日志页已同步前2048字节，`wal.durable` 表示完整页已同步、调用尚未返回。回调可阻塞或结束进程。演练中的每次接班都重新打开原目录。
