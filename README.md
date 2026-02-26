# 機器破解 — 百家樂預測系統
## Baccarat Prediction System

A statistical baccarat (百家樂) hand analyzer that uses pattern recognition on historical card sequences to estimate win/lose/tie probabilities and Expected Value (EV) for each round.

Originally written in C++, ported and debugged to Python.

---

## How It Works

The program tracks **card sequences** across rounds and looks for repeating patterns called "lines" — groups of cards that tend to appear together in a consistent order. When a new round begins, it:

1. Identifies active lines from the previous game's card data
2. Generates all valid 6-card arrangements (3,480 combinations) via depth-first search
3. Filters combinations based on which candidate cards are still in play
4. Runs full baccarat draw rules on every valid combination
5. Weights each outcome by its probability and outputs:
   - Win probability for Player (閒), Banker (莊), and Tie (和)
   - Expected Value (EV) for each betting option
   - Pair (對子) probabilities and EV

### Card Encoding

Cards are encoded as 2–3 digit numbers:

| Digit(s) | Meaning |
|----------|---------|
| Hundreds | Suit / colour |
| Tens     | Pile group (1–4) |
| Units    | Card face value (1–9; 0 = 10/J/Q/K) |

Example: `312` → suit 3, pile 1, value 2.

---

## Requirements

- Python 3.7+
- No external libraries needed (standard library only)

---

## Usage

```bash
python3 baccarat_predictor.py
```

### Startup prompt

```
請輸入是否為第一局? (1/0 = 是/否)
```

| Input | Meaning |
|-------|---------|
| `0`   | Not the first game — loads built-in historical data (百 1-3) as the reference |
| `1`   | First game — you record the card sequence manually |

### Per-round input

Each round, enter **6 cards** one at a time in the order:

```
閒(Player)  莊(Banker)  閒  莊  閒  莊
```

- Enter `0` if the 5th or 6th card was not drawn (player/banker stood on their first two cards).
- Enter `888` to finish the current round and advance to the next.
- Enter any **negative number** to exit the program.

### Example session

```
目前為第 2 局，請一次輸入六張牌
(依照 [閒 莊 閒 莊 閒 莊] 之順序，不足需補零，本輪結束請輸入888，輸入負數可中斷程式)
34
21
15
43
0
0
888

下張牌之可能來源:
  34  21  15
  43  0   0
  ...

P: 3  B: 2
總排列組合數 = 512

閒家贏之機率: 0.4412
莊家贏之機率: 0.4581
和局之機率:   0.0950
閒對之機率:   0.0712
莊對之機率:   0.0634

閒：莊：和 = 45.72% : 47.47% : 9.84%

EV 閒：莊：和 = -0.1056 : -0.0506 : -0.1376
對子 EV 閒：莊 = -0.2168 : -0.3026
```

---

## Output Reference

| Field | Description |
|-------|-------------|
| `P` / `B` | Number of detected lines for Player / Banker |
| `總排列組合數` | Total valid card combinations evaluated |
| `閒家贏之機率` | Estimated probability of Player win |
| `莊家贏之機率` | Estimated probability of Banker win |
| `和局之機率` | Estimated probability of Tie |
| `閒對 / 莊對之機率` | Estimated probability of Player / Banker pair |
| `EV 閒：莊：和` | Expected value per unit bet on Player / Banker / Tie |
| `對子 EV` | Expected value per unit bet on Player pair / Banker pair |

**EV interpretation:** A positive EV means the bet has a statistical edge in this scenario. Standard casino house edge means most EVs will be negative.

---

## Betting Payout Assumptions

| Bet | Payout used in EV calculation |
|-----|-------------------------------|
| Player (閒) | 1 : 1 |
| Banker (莊) | 0.95 : 1 (5% commission) |
| Tie (和) | 8 : 1 |
| Pair (對子) | 11 : 1 |

---

## Known Limitations

- **Pair probability** logic is not fully implemented (carried over from the original C++).
- **EV may skew toward Player** in some edge cases (known issue from original).
- The system is designed around one reference game (百 1-3 dataset). Accuracy depends on how closely future card sequences follow the same patterns.
- This tool is for **statistical analysis and educational purposes only**.

---

## Bugs Fixed vs. Original C++

| Bug | Original C++ | Fixed Python |
|-----|-------------|--------------|
| Out-of-bounds array access | `is_zero[6]` (size-6 array) | `is_zero[5]` |
| Invalid index when k=0 | `card_label[...][k-1]` with k=0 | Guarded with `if k > 0` |
| Division by zero | No guard when `comb_no == 0` | `if comb_no > 0` check added |
| Stale `pre_game` reference | Never updated after initialization | Updated to `current_game - 1` each round |
| Hardcoded combo loop bound | `for i in range(3480)` | Uses actual computed `combo_count` |

---

## Project Structure

```
.
└── baccarat_predictor.py   # Main program (all logic in one file)
```

---

## Disclaimer

This software is for **educational and research purposes only**. It does not guarantee any gambling outcomes. Please gamble responsibly and within the laws of your jurisdiction.
