"""Display-only campaign progress; ranks depend on completed tasks."""


def campaign_progress(solved_count, total_tasks):
    ranks = ((0, "Кадет"), (3, "Корнет"), (7, "Поручик"), (15, "Штабс-ротмистр"), (25, "Мастер SQL"))
    rank_index = max(i for i, (threshold, _) in enumerate(ranks) if solved_count >= threshold)
    threshold, rank = ranks[rank_index]
    next_rank = ranks[rank_index + 1] if rank_index + 1 < len(ranks) else None
    return {
        "rank": rank,
        "level": rank_index + 1,
        "next_rank": next_rank[1] if next_rank else None,
        "remaining": max(0, next_rank[0] - solved_count) if next_rank else 0,
        "rank_percent": min(100, round((solved_count - threshold) / (next_rank[0] - threshold) * 100)) if next_rank else 100,
        "percent": round(solved_count / total_tasks * 100) if total_tasks else 0,
        "badges": [
            {"symbol": "✦", "name": "Первый приказ", "description": "Решить 1 миссию", "earned": solved_count >= 1},
            {"symbol": "⚑", "name": "В строю", "description": "Решить 3 миссии", "earned": solved_count >= 3},
            {"symbol": "✺", "name": "Тактик", "description": "Решить 7 миссий", "earned": solved_count >= 7},
            {"symbol": "♜", "name": "Стратег", "description": "Решить 15 миссий", "earned": solved_count >= 15},
        ],
    }
