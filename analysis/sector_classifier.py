
from analysis.relative_strength import rank_sectors


def classify_rotation(rs_20d, rs_5d):
    # Compare recent daily relative performance
    # with the 20-session average.
    recent_rate = rs_5d / 5
    longer_rate = rs_20d / 20

    momentum = recent_rate - longer_rate

    if rs_20d >= 0 and momentum >= 0:
        phase = "leading"

    elif rs_20d >= 0 and momentum < 0:
        phase = "weakening"

    elif rs_20d < 0 and momentum >= 0:
        phase = "improving"

    else:
        phase = "lagging"

    return phase, round(momentum, 4)


def classify_sectors():
    sectors = rank_sectors()

    results = []

    for sector in sectors:
        phase, momentum = classify_rotation(
            sector["rs_20d"],
            sector["rs_5d"],
        )

        results.append({
            **sector,
            "rotation_phase": phase,
            "relative_momentum": momentum,
        })

    return results


def main():
    print("\n===== SECTOR ROTATION CLASSIFIER =====\n")

    results = classify_sectors()

    print(
        f"{'ETF':<6}"
        f"{'20D RS':>10}"
        f"{'5D RS':>10}"
        f"{'Momentum':>12}"
        f"{'Phase':>14}"
    )

    print("-" * 52)

    for sector in results:
        print(
            f"{sector['symbol']:<6}"
            f"{sector['rs_20d']:>+9.2f}%"
            f"{sector['rs_5d']:>+9.2f}%"
            f"{sector['relative_momentum']:>+12.4f}"
            f"{sector['rotation_phase']:>14}"
        )

    print("\nRotation classification complete.")


if __name__ == "__main__":
    main()
