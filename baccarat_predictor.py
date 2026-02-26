#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
機器破解 - 百家樂預測系統 (Baccarat Prediction System)
Converted from C++ to Python.

Known issues carried over from original C++:
  - Pair (對子) probability calculation is incomplete
  - EV tends to bias toward player/閒家

Bugs fixed in this Python version:
  - is_zero[6] out-of-bounds → corrected to is_zero[5]
  - card_label[...][k-1] when k=0 gives wrong index → guarded with k > 0
  - Division by zero when comb_no == 0 → guarded
  - pre_game never updated in main loop → now updated each round
  - Hardcoded 3480 combo loop → uses actual computed count
"""

import sys
sys.setrecursionlimit(10000)

# ─── Constants ──────────────────────────────────────────────────────────────
GAME_TOTAL  = 100
GENRE       = 2       # 0 = player (閒), 1 = banker (莊)
SINGLE_PILE = 200
LAY         = 6       # cards per baccarat hand (6 slots total)
MAX_COMBOS  = 3600

# ─── Historical card data (百 1-3) ──────────────────────────────────────────
P_ORI = [
    45, 26, 210, 28, 23, 13, 28, 18, 21, 37, 11, 111, 25, 34, 113, 17, 42, 211,
    44, 22, 33, 37, 210, 34, 411, 43, 15, 29, 34, 11, 29, 17, 23, 17, 411, 48,
    41, 25, 111, 24, 210, 111, 412, 46, 42, 211, 43, 11, 38, 17, 24, 42, 411, 43,
    34, 311, 311, 44, 41, 411, 110, 112, 310, 311, 410, 34, 27, 34, 47, 212, 35,
    16, 25, 213, 18, 32, 411, 19, 46, 312, 112, 41, 49, 111, 48, 45, 411, 27, 49,
    27, 29, 45, 210, 112, 111, 212, 37, 42, 23, 36, 112, 43, 15, 39, 12, 25, 312,
    38, 13, 110, 38, 33, 210, 35, 49, 49, 13, 413, 44, 36, 29, 13, 14, 31, 32,
    113, 213, 213, 310, 212, 312, 36, 16, 31, 13, 27, 413, 48, 49, 212, 46, 413,
    110, 310, 313, 47, 28, 410, 47, 44, 313, 410, 413, 410,
]

B_ORI = [
    23, 13, 34, 31, 45, 310, 16, 110, 21, 31, 16, 15, 38, 36, 310, 24, 12, 39,
    313, 17, 18, 24, 33, 15, 412, 45, 311, 38, 12, 12, 412, 48, 18, 36, 48, 210,
    35, 29, 32, 211, 46, 213, 112, 36, 19, 39, 312, 34, 413, 113, 47, 35, 11, 211,
    25, 33, 28, 113, 47, 26, 13, 15, 15, 21, 27, 43, 44, 39, 16, 210, 410, 413,
    42, 112, 110, 31, 32, 12, 31, 19, 213, 412, 21, 28, 11, 413, 18, 313, 312, 48,
    18, 26, 33, 24, 43, 17, 113, 411, 46, 413, 37, 47, 24, 43, 412, 211, 43, 16,
    45, 26, 211, 22, 32, 113, 26, 29, 35, 23, 18, 37, 44, 38, 310, 41, 26, 31, 41,
    37, 18, 213, 39, 21, 28, 410, 25, 313, 24, 33, 14, 211, 42, 26, 112, 27, 312,
    11, 38,
]

# Probability of a card spacing (0 = same slot, 1 = 1 apart, etc.)
PROB_CARD = [0.05, 0.13, 0.17, 0.38, 0.15]

# ─── Mutable global state ────────────────────────────────────────────────────
card       = [[[0] * SINGLE_PILE for _ in range(GENRE)] for _ in range(GAME_TOTAL)]
card_label = [[[0] * SINGLE_PILE for _ in range(GENRE)] for _ in range(GAME_TOTAL)]

current_game = 1
pre_game     = 0
ccc          = 1      # running card counter
ccc_for_p    = 0
ccc_for_b    = 0

pile_label   = -1
end_of_pile  = [0] * 8
line_pb      = [0, 0]

# Combination tables
combo_count  = 0
arrangement  = [0] * LAY
list_combos  = [[0] * LAY for _ in range(MAX_COMBOS)]
total_prob   = [0.0] * MAX_COMBOS
comb_no      = 0

# Baccarat result accumulators
pw = bw = tie = paired_p = paired_b = 0
pw_t = bw_t = tie_t = paired_p_t = paired_b_t = 0.0


# ─── Probability calculation ─────────────────────────────────────────────────
def prob_calc(input_p: list, prob_no: int) -> None:
    """Assign total_prob[prob_no] based on intra-pile card spacing."""
    total_prob[prob_no] = 1.0
    for pile in range(1, 5):
        dist = -1
        for j in range(LAY):
            if input_p[j] // 10 == pile:
                if dist == -1:
                    dist = 0
                else:
                    if 0 <= dist < len(PROB_CARD):
                        total_prob[prob_no] *= PROB_CARD[dist]
                    dist = 0
            elif dist != -1:
                dist += 1


# ─── Baccarat outcome calculation ────────────────────────────────────────────
def baccarat_result(input_cards: list) -> None:
    """
    Determine win/lose/tie/pair for a 6-card baccarat hand.
    Cards are ordered: [p1, b1, p2, b2, p3, b3]
    """
    global pw, bw, tie, paired_p, paired_b, comb_no

    player = [input_cards[0], input_cards[2], input_cards[4]]
    banker = [input_cards[1], input_cards[3], input_cards[5]]
    is_zero = [1 if c == 0 else 0 for c in input_cards]

    # Face cards (10, J, Q, K) count as 0 in baccarat
    p2 = [0 if v > 9 else v for v in player]
    b2 = [0 if v > 9 else v for v in banker]

    # Pairs (first two cards of same value)
    if player[0] == player[1]:
        paired_p = 1
    if banker[0] == banker[1]:
        paired_b = 1

    p_sum = (p2[0] + p2[1]) % 10
    b_sum = (b2[0] + b2[1]) % 10

    # Natural (8 or 9) — no further cards drawn
    if p_sum in (8, 9):
        if b_sum in (8, 9):
            if   p_sum == b_sum: tie = 1
            elif p_sum >  b_sum: pw  = 1
            else:                bw  = 1
        else:
            pw = 1
        return

    if b_sum in (8, 9):
        bw = 1
        return

    # Drawing rules
    p_draws = p_sum <= 5

    if not p_draws:
        b_draws = b_sum <= 5
    else:
        # Banker drawing depends on player's 3rd card
        p3 = p2[2]
        if   b_sum <= 2:          b_draws = True
        elif b_sum == 3:          b_draws = (p3 != 8)
        elif b_sum == 4:          b_draws = (2 <= p3 <= 7)
        elif b_sum == 5:          b_draws = (4 <= p3 <= 7)
        elif b_sum == 6:          b_draws = (p3 in (6, 7))
        else:                     b_draws = False

    p_total = (p_sum + (p2[2] if p_draws else 0)) % 10
    b_total = (b_sum + (b2[2] if b_draws else 0)) % 10

    if   p_total > b_total: pw  = 1
    elif p_total < b_total: bw  = 1
    else:                   tie = 1

    # BUG FIX: Original C++ checked is_zero[5] (player 3rd card) and is_zero[6]
    # (out-of-bounds!) for banker 3rd card.
    # Correct: player's 3rd card = input_cards[4] → is_zero[4]
    #          banker's 3rd card = input_cards[5] → is_zero[5]
    if (p_draws and is_zero[4]) or (b_draws and is_zero[5]):
        pw = bw = tie = paired_p = paired_b = 0
        comb_no -= 1


# ─── Combination generator (DFS) ─────────────────────────────────────────────
def dfs(layer: int) -> None:
    """Generate all valid 6-card arrangements: 4 piles, at most 3 cards each."""
    global combo_count
    if layer == LAY:
        cc = [0, 0, 0, 0]
        for j in range(LAY):
            cc[arrangement[j]] += 1
        if all(c < 4 for c in cc):
            ans = [0] * LAY
            rec = [0, 0, 0, 0]
            for j in range(LAY):
                p = arrangement[j]
                ans[j] = 10 * (p + 1) + rec[p] + 1
                rec[p] += 1
            list_combos[combo_count][:] = ans
            prob_calc(ans, combo_count)
            combo_count += 1
        return
    for i in range(4):
        arrangement[layer] = i
        dfs(layer + 1)


# ─── Line detection ───────────────────────────────────────────────────────────
def detect_lines(pre_g: int) -> None:
    """
    Scan card_label for ascending-label sequences ('lines') and label them
    with negative pile_label values.
    """
    global pile_label, end_of_pile

    for si in range(SINGLE_PILE - 1, 0, -1):
        for pb in range(GENRE):
            cl = card_label[pre_g][pb]

            # Collect up to 4 labels going backwards from si
            vals = [cl[si - offset] if (si - offset) >= 0 else -9999
                    for offset in range(4)]

            interval = 8

            # Detect new line head (3 strictly ascending consecutive labels)
            if (vals[0] >= 0
                    and vals[1] > 0
                    and vals[2] > 0
                    and vals[3] > 0
                    and vals[1] < vals[2] < vals[3]
                    and (vals[2] - vals[1]) < interval
                    and (vals[3] - vals[2]) < interval):

                c1 = (-pile_label < 5 and si <= SINGLE_PILE * 0.35)
                c2 = (-pile_label >= 5 and si <= SINGLE_PILE * 0.70)

                if c1 or c2:
                    e = cl[si - 1]
                    end_of_pile[-pile_label - 1] = e

                    # Clear all previous occurrences of this label value
                    for sj in range(SINGLE_PILE):
                        if cl[sj] == e:
                            cl[sj] = 0

                    # Mark head
                    cl[si - 1] = pile_label

                    # Extend the line backwards
                    k = 0
                    while True:
                        ci  = si - k - 1
                        ci2 = si - k - 2
                        if (ci >= 0 and ci2 >= 0
                                and cl[ci] < 0
                                and cl[ci2] > 0
                                and cl[ci2] >= end_of_pile[-pile_label - 1]):
                            a = cl[ci2]
                            end_of_pile[-pile_label - 1] = a
                            for sj in range(SINGLE_PILE):
                                if cl[sj] == a:
                                    cl[sj] = 0
                            cl[ci2] = pile_label
                        else:
                            break
                        k += 1

                    pile_label -= 1

            # Extend an already-labeled line's tail
            if (si > 0
                    and cl[si] < 0
                    and cl[si - 1] > 0
                    and end_of_pile[-cl[si] - 1] <= cl[si - 1]):

                c         = cl[si - 1]
                eop_idx   = -cl[si] - 1
                end_of_pile[eop_idx] = c

                for sj in range(SINGLE_PILE):
                    if cl[sj] == c:
                        cl[sj] = 0

                cl[si - 1] = cl[si]

                k = 1
                while True:
                    ck  = si - k
                    ck1 = si - k - 1
                    if (ck >= 0 and ck1 >= 0
                            and cl[ck] < 0
                            and cl[ck1] > 0
                            and end_of_pile[-cl[ck] - 1] <= cl[ck1]):
                        c = cl[ck1]
                        end_of_pile[-cl[ck] - 1] = c
                        for sj in range(SINGLE_PILE):
                            if cl[sj] == c:
                                cl[sj] = 0
                        cl[ck1] = cl[ck]
                    else:
                        break
                    k += 1


def count_lines(pre_g: int) -> None:
    """Count distinct labelled lines for player and banker."""
    line_pb[0] = 0
    line_pb[1] = 0

    for pb in range(GENRE):
        cl = card_label[pre_g][pb]
        for k in range(SINGLE_PILE):
            curr = cl[k]
            # BUG FIX: guard k-1 when k=0 (original C++ accessed index -1)
            prev = cl[k - 1] if k > 0 else 0

            if curr >= 0 and prev < 0:
                line_pb[pb] += 1
            if curr < 0 and prev < 0 and curr != prev:
                line_pb[pb] += 1


# ─── Find possible card combinations ─────────────────────────────────────────
def find_comb_list(pre_g: int) -> list:
    """
    Return up to 4 groups of 3 candidate cards based on detected lines.
    Each group represents a 'pile' that could contribute the next card.
    """
    comb_list = [[0] * 3 for _ in range(4)]
    comb = 0
    j = -1

    while j >= pile_label:
        restarted = False
        for pb in range(GENRE):
            if restarted:
                break
            for si in range(SINGLE_PILE - 1, 1, -1):
                cl = card_label[pre_g][pb]

                if cl[si] == j and cl[si - 2] < 0 and cl[si - 2] != cl[si]:
                    # Finished line — skip to next j
                    j -= 1
                    restarted = True
                    break

                elif cl[si] == j and cl[si - 1] >= 0:
                    if cl[si - 1] >= 0:
                        comb_list[comb][0] = card[pre_g][pb][si - 1]
                    if cl[si - 2] >= 0:
                        comb_list[comb][1] = card[pre_g][pb][si - 2]
                    if si >= 3 and cl[si - 3] >= 0:
                        comb_list[comb][2] = card[pre_g][pb][si - 3]
                    comb = (comb + 1) % 4

        if not restarted:
            j -= 1

    return comb_list


# ─── Main ─────────────────────────────────────────────────────────────────────
def main() -> None:
    global current_game, pre_game, ccc, ccc_for_p, ccc_for_b
    global comb_no, pw, bw, tie, paired_p, paired_b
    global pw_t, bw_t, tie_t, paired_p_t, paired_b_t

    # Pre-compute all valid 6-card arrangements
    print("初始化排列組合中…")
    dfs(0)
    print(f"共 {combo_count} 種排列組合\n")

    # ── Ask whether this is the first game ──────────────────────────────────
    while True:
        print("請輸入是否為第一局? (1/0 = 是/否)")
        print("[若非第一局則預設為第二局並利用原始資料]")
        try:
            first = int(input().strip())
        except (ValueError, EOFError):
            print("請重新輸入")
            continue

        if first == 1:
            current_game = 0
            break
        elif first == 0:
            current_game = 1
            for i in range(SINGLE_PILE):
                card[0][0][i] = P_ORI[i] if i < len(P_ORI) else 0
                card[0][1][i] = B_ORI[i] if i < len(B_ORI) else 0
            break
        else:
            print("請重新輸入")

    # ── First-game recording mode ────────────────────────────────────────────
    while current_game == 0:
        p_count = b_count = 0
        print("\n目前為第一局，正在紀錄新牌局，請一次輸入六張牌")
        print("(依照 [閒 莊 閒 莊 閒 莊] 之順序，不足需補零，本輪結束請輸入888，輸入負數可中斷程式)")

        for i in range(LAY):
            try:
                val = int(input().strip())
            except (ValueError, EOFError):
                continue

            if val == 888:
                current_game = 1
                break
            elif val < 0:
                return
            elif val > 0:
                if i % 2 == 0:
                    card_label[current_game][0][p_count] = val
                    p_count += 1
                else:
                    card_label[current_game][1][b_count] = val
                    b_count += 1

    # ── Main game loop ───────────────────────────────────────────────────────
    while current_game != 0:
        # BUG FIX: update pre_game each round (original C++ never updated it)
        pre_game  = current_game - 1
        ccc_for_p = 0
        ccc_for_b = 0

        print(f"\n目前為第 {current_game + 1} 局，請一次輸入六張牌")
        print("(依照 [閒 莊 閒 莊 閒 莊] 之順序，不足需補零，本輪結束請輸入888，輸入負數可中斷程式)")

        for i in range(LAY):
            try:
                val = int(input().strip())
            except (ValueError, EOFError):
                continue

            if val == 888:
                current_game += 1
                break
            if val < 0:
                return
            if val > 0:
                # Mark this card's occurrence in previous game's label array
                for j in range(SINGLE_PILE):
                    if card[pre_game][0][j] == val and card_label[pre_game][0][j] >= 0:
                        card_label[pre_game][0][j] = ccc
                    if card[pre_game][1][j] == val and card_label[pre_game][1][j] >= 0:
                        card_label[pre_game][1][j] = ccc

                # Record card in current game
                if i % 2 == 0:
                    card[current_game][0][ccc_for_p] = val
                    ccc_for_p += 1
                else:
                    card[current_game][1][ccc_for_b] = val
                    ccc_for_b += 1

                ccc += 1

            # Update line labels after each card entry
            detect_lines(pre_game)
            count_lines(pre_game)

        # ── After all 6 cards: find combinations and output ─────────────────
        comb_list = find_comb_list(pre_game)

        print("\n下張牌之可能來源:")
        for row in comb_list:
            print("  " + "  ".join(str(v) for v in row))
        print()

        # Only compute probabilities when enough lines exist and data is available
        if 3 <= line_pb[0] + line_pb[1] <= 8 and comb_list[2][0] != 0:
            for ci in range(combo_count):
                input_bac = [0] * 6
                valid = True

                for sj in range(6):
                    lx = list_combos[ci][sj] // 10 - 1
                    ly = list_combos[ci][sj] % 10 - 1

                    if 0 <= lx < 4 and 0 <= ly < 3:
                        v = comb_list[lx][ly]
                    else:
                        valid = False
                        break

                    # Strip colour/suit encoding (hundreds digit is suit)
                    if   v > 100: v = v % 100
                    elif v > 10:  v = v % 10
                    input_bac[sj] = v

                if not valid:
                    continue

                # All four mandatory cards must be non-zero
                if all(input_bac[k] != 0 for k in range(4)):
                    comb_no += 1
                    pw = bw = tie = paired_p = paired_b = 0
                    baccarat_result(input_bac)
                    pw_t       += pw       * total_prob[ci]
                    bw_t       += bw       * total_prob[ci]
                    tie_t      += tie      * total_prob[ci]
                    paired_p_t += paired_p * total_prob[ci]
                    paired_b_t += paired_b * total_prob[ci]

        print(f"P: {line_pb[0]}  B: {line_pb[1]}")
        print(f"總排列組合數 = {comb_no}\n")

        # BUG FIX: guard against division by zero (original C++ had no guard)
        if comb_no > 0:
            print(f"閒家贏之機率: {pw_t / comb_no:.4f}")
            print(f"莊家贏之機率: {bw_t / comb_no:.4f}")
            print(f"和局之機率:   {tie_t / comb_no:.4f}")
            print(f"閒對之機率:   {paired_p_t / comb_no:.4f}")
            print(f"莊對之機率:   {paired_b_t / comb_no:.4f}")

            total_t = pw_t + bw_t + tie_t
            if total_t > 0:
                print(f"\n閒：莊：和 = "
                      f"{pw_t * 100 / total_t:.2f}% : "
                      f"{bw_t * 100 / total_t:.2f}% : "
                      f"{tie_t * 100 / total_t:.2f}%\n")

                bet_b    = 0.95
                bet_tie  = 8
                bet_pair = 11

                EV_P   = (pw_t  / total_t) * 1       - (1 - pw_t  / total_t)
                EV_B   = (bw_t  / total_t) * bet_b   - (1 - bw_t  / total_t)
                EV_tie = (tie_t / total_t) * bet_tie  - (1 - tie_t / total_t)

                print(f"EV 閒：莊：和 = {EV_P:.4f} : {EV_B:.4f} : {EV_tie:.4f}")
                print(f"對子 EV 閒：莊 = "
                      f"{(paired_p_t / total_t) * bet_pair - (1 - paired_p_t / total_t):.4f} : "
                      f"{(paired_b_t / total_t) * bet_pair - (1 - paired_b_t / total_t):.4f}")
        else:
            print("無足夠資料計算機率")

        print()

        # Reset accumulators for next round
        pw_t = bw_t = tie_t = paired_p_t = paired_b_t = 0.0
        comb_no = 0


if __name__ == "__main__":
    main()
