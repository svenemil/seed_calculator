"""Seed calculator core.

Formula (from "The Karma of Love", Geshe Michael Roach, Q42 p. 244-250):

            (n * i) ^ d
    R = ---------------------  /  f
          n * s * (n / 2)

    n = new seeds per second
    i = duration of incident in seconds
    d = days until harvest
    s = seconds in 24h = 86400
    f = Four powers factor (1, 16.25, 32.5, 65, 130); divides the result

R = days worth of seeds you will harvest.

Results grow explosively with d, so all maths is done with Decimal and an
unbounded exponent range. Nothing here is stored; only inputs are persisted.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Context, Decimal, MAX_EMAX, MIN_EMIN

SECONDS_PER_DAY = 86400
FOUR_POWERS_FACTORS = (1, 16.25, 32.5, 65, 130)

CTX = Context(prec=40, Emax=MAX_EMAX, Emin=MIN_EMIN)


@dataclass
class Result:
    value: Decimal

    @property
    def log10(self) -> float:
        if self.value <= 0:
            return float("-inf")
        return float(self.value.log10(CTX))

    def mantissa_exponent(self, digits: int = 4) -> tuple[str, int]:
        """Return (mantissa, exponent) so that value = mantissa * 10^exponent."""
        if self.value == 0:
            return "0", 0
        exp = self.value.adjusted()
        mant = self.value.scaleb(-exp, CTX)
        mant_str = f"{mant:.{digits - 1}f}"
        if mant_str.startswith("10"):  # rounding overflow, e.g. 9.9999 -> 10.000
            exp += 1
            mant_str = f"{Decimal(mant_str) / 10:.{digits - 1}f}"
        return mant_str, exp

    def to_dict(self) -> dict:
        mant, exp = self.mantissa_exponent()
        small = abs(exp) < 15
        return {
            "value": format(self.value.quantize(Decimal("0.001"), context=CTX), "f") if small else None,
            "mantissa": mant,
            "exponent": exp,
            "log10": self.log10,
            "scientific": f"{mant}e{exp}",
        }


def calculate(n: float, i: float, d: float, f: float = 1, s: int = SECONDS_PER_DAY) -> Result:
    if n <= 0 or i <= 0 or f <= 0:
        raise ValueError("n, i and f must be positive")
    if d < 0:
        raise ValueError("d must be zero or positive")
    dn, di, dd, df, ds = (Decimal(str(x)) for x in (n, i, d, f, s))
    numerator = CTX.power(CTX.multiply(dn, di), dd)
    denominator = dn * ds * (dn / 2)
    return Result(CTX.divide(CTX.divide(numerator, denominator), df))


def series(n: float, i: float, d: float, f: float = 1, points: int = 200) -> list[dict]:
    """log10 of the result for each day from 0 to d (sampled to at most `points`)."""
    total = int(d)
    if total <= 0:
        return [{"day": 0, "log10": calculate(n, i, 0, f).log10}]
    step = max(1, total // points)
    days = list(range(0, total + 1, step))
    if days[-1] != total:
        days.append(total)
    return [{"day": day, "log10": calculate(n, i, day, f).log10} for day in days]
