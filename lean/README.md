# 形式化范围

使用 lean-toolchain 固定 Lean 4.19.0。该证明只依赖 Lean 的 Std 和内核，无需 mathlib。运行以下命令即可重新检查定理与公理依赖。

```sh
lake build
lake env lean Visibility.lean
```

| 定理 | 假设与结论 | 对应的实验实现 |
|---|---|---|
| mask_interval | 自然数位置、零起始、q < n，窗口宽含自身。判断 k ≤ q 且 q−k < w 等价于处于截断的半开区间；允许 w=0 的空区间 | study/model.py 的 local_mask，用有符号差构建两个布尔条件 |
| row_width | 半开整数区间长度为 min(w, q+1)。不要求 w ≤ n | study/smoke.py 枚举行和；w=0 只用于检查掩码语义 |
| full_row | 当前查询在序列内时，以序列长作窗宽得到 q+1 个键 | 原生因果前向与显式 W=T 前向比较 |
| equal_budget | 对于固定 n、w 和互为排列的布尔层列表，逐层直接可见位置对总数相等；同层数、同全局层数的两种布局可由置换连接 | 每个稀疏布局固定相同的 k、W、T；full 参照的 k 不同 |
| mem_keys、keys_length | 以步长 1 枚举区间中的自然数；成员当且仅当掩码允许该键，枚举长度为 min(w,q+1) | 布尔掩码每行的允许位置及行和 |
| equal_budget_of_count | 仅假设两布局总层数相同且全局层计数相同，推出直接位置对总数相同 | 所有 3/12 全局层对照满足这个假设 |

pairs 按查询位置累加区间宽度，layoutPairs 按层累加 pairs。计数针对单条序列和一个注意力头，任务训练不填充、不跨样本注意。具体边界覆盖 n∈{0,1,2,7,64,65}、w∈{0,1,2,5,64,65,70}。真实模型的反例与数值等价记录在 evidence/pilot/smoke.json。七条定理的 #print axioms 输出位于 evidence/lean-axioms.txt，lake build 的实际输出位于 evidence/lean-build.txt。跨层信息传递与层的重要性由经验实验考察。
