# Polymarket 套利扫描

扫描 Polymarket 上的互斥多选事件、日期阶梯（date ladder）和嵌套市场，计算扣除手续费后是否存在无风险套利，并附上高价买入 NO 的「收租」例子。

本项目由我的 AI 助手 Grok Bot（capoo）协助完成制作。

## 它做什么

- `fetch.py`：用公开 API 按事件 slug 抓取市场信息和 YES/NO 订单簿，写入 `data/`。
- `show.py`：打印已抓取事件的最优买卖价。
- `lockstep.py`：在互斥多选事件上，按档位同步吃完所有结果的 YES（或全部 NO），扣除 taker 手续费后看净利和深度。

完整快照体积很大（一次全站活跃事件约 1.3GB），本仓库只提供裁剪后的 `samples/` 样例，用来展示数据结构。自行抓取的 JSON 请放在 `data/`，该目录下的数据文件不会被提交。

## 手续费

公式（由 taker 支付）：

```text
fee = 份数 × feeRate × p × (1 − p)
```

其中 `p` 是成交价格。2026-12-06 扫描时，费率取自各市场 `feeSchedule` 字段及 [Polymarket 手续费说明](https://docs.polymarket.com/trading/fees)，例如：AI 榜单类为 0.05，外星人相关市场为 0.01，美联储相关市场为 0.01。

同期参照的无风险利率：FRED DGS3MO（3 个月美债）4.34%（2026-12-03）。

## 2026-12-06 扫描结论

抓取时间：2026-12-06 13:29–13:40（Asia/Shanghai）。

- 全站活跃事件快照约 16744 个。
- 对 91 个互斥多选事件拉取了 YES 订单簿，并用逐档深度加手续费做了检查。
- **扣除手续费后，没有发现无风险套利。**
- 个别盘口存在很薄的「近套利」，扣费后每份利润接近于 0，可成交深度也很小。
- 高价买入几乎注定发生的 NO、靠时间流逝「收租」，**不是套利**：要承担尾部事件风险，以及结算 / 仲裁规则风险。

以上结论只对应当次快照。盘口随时变化，不能直接拿来下单。

## 如何运行

需要 Python 3.10+。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 抓取某个公开事件（写入 data/ev_<slug>.json）
python fetch.py will-the-us-confirm-that-aliens-exist-before-2027
python show.py will-the-us-confirm-that-aliens-exist-before-2027

# 使用仓库自带的样例订单簿，演示互斥市场的扣费计算
python lockstep.py
```

公开接口不需要 API key。如需自行指定接口或输出目录，可设置环境变量 `POLYMARKET_GAMMA_API`、`POLYMARKET_CLOB_API`、`DATA_DIR`。

`samples/` 中的文件说明：

| 文件 | 内容 |
| --- | --- |
| `event.json` | 单个事件（含裁剪后的 YES/NO 订单簿） |
| `negrisk_screen.json` | 互斥多选事件的 YES 订单簿样例（一条事件、若干档位） |
| `candidate.json` | 一条候选事件（含各子市场与费率） |
| `carry_examples.json` | 「收租」类高价 NO 的两个公开市场例子 |

样例里的 token id 已换成占位符，只保留字段形状和当时的价格、数量。

## 免责声明

本项目仅供学习与研究，**不构成投资建议**。文中数据是 2026-12-06 的一次快照，市场盘口和规则可能已经变化，结论也可能过时。预测市场存在本金损失、流动性不足和结算争议等风险。
