"""Synthetic Indonesian demo ledger: ~3 years of income and expenses.

Why synthetic: no public, labelled Indonesian personal-transaction dataset exists
(BPS/Susenas publishes aggregates only). So the *patterns* are anchored on public
Indonesian figures and the text is written the way Indonesian bank statements and
e-wallets look. Everything is deterministic (seed 42).

Anchors (public)
  - UMP DKI Jakarta 2026 = Rp5,729,876 (+6.17% vs 2025's Rp5,396,761): salary scale
    and the ~6%/year January raise.
  - BPS Susenas 2025, DKI Jakarta: Rp2.96M per capita per month, 38.9% food. The
    persona here is a working adult renting a room, so spending is higher than the
    per-capita average; it is NOT calibrated to that food share.
Assumptions (not sourced): merchant prices, subscription fees, ~2.5%/year price
drift, Eid al-Fitr dates (2024-04-10, 2025-03-31, 2026-03-20; may shift a day).

Patterns that matter for the forecaster: Ramadan/Eid bump, THR income, Harbolnas
(11.11, 12.12), December holidays, rent step-ups, subscriptions starting/ending.
Patterns that matter for the classifier: casual Indonesian ("makan siang di
warteg") and bank/e-wallet style ("QRIS INDOMARET JKT"), merchants shared across
categories (Gojek ride vs GoFood), and a few generic descriptions ("POS 8431").

Usage (from backend/, API on :8000, on a fresh database):
    python -m app.scripts.seed_synthetic              # post to the API
    python -m app.scripts.seed_synthetic --dry-run --csv demo_transactions_sample.csv
    python -m app.scripts.seed_synthetic --from-csv <file.csv>  # import a ledger
Then train:  python -m app.scripts.train_classifier
"""

import argparse
import calendar
import csv
import datetime as dt
import random
import statistics
import sys
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

SEED = 42
DEFAULT_MONTHS = 37  # 36 complete months + the current month so far
INFLATION = 0.025  # yearly price drift on variable spending (assumption)
EID_AL_FITR = (dt.date(2024, 4, 10), dt.date(2025, 3, 31), dt.date(2026, 3, 20))
MONTHS_ID = (
    "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
    "September", "Oktober", "November", "Desember",
)  # fmt: skip
CITIES = ("JKT", "BSD", "DEPOK", "BEKASI", "BOGOR", "TANGERANG", "BANDUNG")
EWALLETS = ("GOPAY", "OVO", "DANA", "SHOPEEPAY", "LINKAJA")
GENERIC = (
    "POS {n}", "QRIS {n}", "Transfer {n}", "Debit {n}", "Pembayaran", "Belanja",
    "Bayar", "Misc payment", "Unknown merchant",
)  # fmt: skip


@dataclass(frozen=True)
class Txn:
    date: dt.date
    type: str  # 'income' | 'expense'
    category: str
    description: str
    amount: int  # whole rupiah


@dataclass(frozen=True)
class Spot:
    merchant: str
    items: tuple[str, ...]
    low: int
    high: int
    weight: float = 1.0


def S(merchant: str, low: int, high: int, *items: str, w: float = 1.0) -> Spot:
    return Spot(merchant, items, low, high, w)


SPOTS: dict[str, list[Spot]] = {
    "Groceries": [
        S("Indomaret", 20_000, 220_000, "belanja harian", "snack dan minuman",
          "sabun dan shampo", "air mineral", "telur dan mie instan", w=3),
        S("Alfamart", 20_000, 200_000, "belanja harian", "susu dan roti", "deterjen",
          "minyak goreng", "camilan", w=3),
        S("Alfamidi", 40_000, 250_000, "beras 5kg", "belanja mingguan"),
        S("Superindo", 80_000, 450_000, "sayur dan buah", "daging ayam",
          "belanja mingguan", w=1.5),
        S("Hypermart", 250_000, 700_000, "belanja bulanan", w=0.5),
        S("Pasar Minggu", 20_000, 120_000, "sayur dan lauk", "buah", "ikan dan tempe",
          w=1.5),
        S("Sayurbox", 60_000, 300_000, "sayur organik", "belanja online", w=0.6),
        S("HappyFresh", 80_000, 350_000, "belanja online", "buah dan sayur", w=0.5),
    ],
    "Dining/Coffee": [
        S("Kopi Kenangan", 18_000, 40_000, "kopi susu", "es kopi", "latte", w=2),
        S("Janji Jiwa", 15_000, 32_000, "kopi susu", "es kopi", w=1.5),
        S("Starbucks", 55_000, 110_000, "latte", "frappuccino", "kopi", w=0.8),
        S("Fore Coffee", 22_000, 45_000, "americano", "latte", w=1),
        S("Warteg Bahari", 15_000, 40_000, "makan siang", "makan malam", "nasi telur",
          w=3),
        S("Warung Padang", 25_000, 55_000, "nasi padang", "nasi rendang", w=1.5),
        S("Mie Gacoan", 25_000, 60_000, "mie dan es teh", "makan siang", w=1.5),
        S("Ayam Geprek", 22_000, 45_000, "makan siang", "ayam geprek", w=1.5),
        S("McDonalds", 35_000, 95_000, "paket hemat", "makan malam", w=1),
        S("KFC", 35_000, 95_000, "paket ayam", "makan malam", w=1),
        S("Bakso Pak Kumis", 20_000, 50_000, "bakso", "soto ayam", "sate ayam", w=1.5),
        S("Gojek", 35_000, 120_000, "GoFood makan malam", "pesan makanan", w=1.5),
        S("Grab", 35_000, 120_000, "GrabFood", "pesan makan siang", w=1.5),
        S("ShopeeFood", 30_000, 100_000, "pesan makanan", "ayam bakar", w=0.8),
        S("Sushi Tei", 120_000, 350_000, "makan malam bareng teman", w=0.3),
    ],
    "Transportation": [
        S("Gojek", 12_000, 70_000, "GoRide", "GoCar ke kantor", "pulang kantor", w=5),
        S("Grab", 14_000, 120_000, "GrabBike", "GrabCar", "ke stasiun", w=3),
        S("Maxim", 10_000, 60_000, "ojek online", "taksi online", w=0.8),
        S("KRL Commuterline", 50_000, 200_000, "top up kartu", "top up e-money", w=0.7),
        S("TransJakarta", 50_000, 150_000, "top up e-money", "isi saldo kartu", w=0.4),
        S("MRT Jakarta", 14_000, 40_000, "tiket MRT", "naik MRT", w=0.8),
        S("SPBU Pertamina", 40_000, 150_000, "Pertalite", "Pertamax", "isi bensin",
          w=1.2),
        S("E-toll", 100_000, 300_000, "top up e-toll", "saldo tol", w=0.25),
        S("Parkir", 3_000, 15_000, "parkir mall", "parkir kantor", w=2),
    ],
    "Utilities": [
        S("PLN", 100_000, 250_000, "token listrik", "beli token PLN", w=3),
        S("Telkomsel", 50_000, 150_000, "paket data", "pulsa", w=2),
        S("XL", 50_000, 120_000, "paket data", w=0.6),
        S("PDAM", 60_000, 150_000, "tagihan air", w=0.4),
        S("Gas LPG", 22_000, 100_000, "isi ulang gas", w=0.4),
        S("Tokopedia", 50_000, 100_000, "beli pulsa", "token listrik", w=0.4),
        S("Iuran RT", 50_000, 100_000, "iuran kebersihan dan keamanan", w=1),
    ],
    "Healthcare": [
        S("Kimia Farma", 20_000, 180_000, "obat flu", "vitamin C", "obat sakit kepala",
          w=3),
        S("Apotek K24", 20_000, 150_000, "obat batuk", "vitamin", w=1.5),
        S("Halodoc", 30_000, 120_000, "konsultasi dokter", w=1),
        S("Klinik Sehat", 150_000, 450_000, "periksa dokter", "cek darah", w=0.6),
        S("Dokter Gigi", 200_000, 600_000, "scaling gigi", "periksa gigi", w=0.3),
    ],
    "Education": [
        S("Udemy", 100_000, 400_000, "kursus online", "kelas python", w=1),
        S("Dicoding", 150_000, 800_000, "kelas pemrograman", "sertifikasi", w=0.6),
        S("Gramedia", 50_000, 300_000, "beli buku", "alat tulis", w=1.5),
        S("Kursus Bahasa", 300_000, 1_500_000, "les bahasa Inggris", "tes IELTS",
          w=0.4),
        S("Fotokopi", 10_000, 60_000, "print dan jilid", "fotokopi materi", w=1),
    ],
    "Entertainment": [
        S("CGV", 40_000, 120_000, "tiket nonton", "nonton film", w=2),
        S("XXI", 40_000, 120_000, "tiket bioskop", "nonton film", w=2),
        S("Steam", 50_000, 250_000, "beli game", "game sale", w=0.8),
        S("Mobile Legends", 15_000, 250_000, "top up diamond", w=1),
        S("Shopee", 15_000, 150_000, "top up diamond game", w=0.3),
        S("Timezone", 60_000, 200_000, "main bareng teman", "bowling", w=0.8),
        S("Ancol", 100_000, 400_000, "tiket wisata", "jalan-jalan akhir pekan", w=0.4),
    ],
    "Shopping": [
        S("Shopee", 25_000, 600_000, "order case HP", "sepatu", "charger", "kaos",
          "skincare", w=4),
        S("Tokopedia", 25_000, 600_000, "belanja online", "headset", "kemeja", w=3),
        S("Lazada", 30_000, 500_000, "pesanan", "perlengkapan rumah", w=1.5),
        S("TikTok Shop", 20_000, 300_000, "checkout keranjang", "baju", w=1.5),
        S("Uniqlo", 150_000, 700_000, "kemeja", "celana", w=0.8),
        S("Erigo", 150_000, 450_000, "hoodie", "kaos", w=0.6),
        S("Zalora", 150_000, 600_000, "jaket", "sepatu", w=0.6),
        S("Miniso", 50_000, 250_000, "perlengkapan", w=0.8),
        S("IKEA", 100_000, 500_000, "lampu meja", "rak", w=0.5),
        S("Watsons", 40_000, 300_000, "skincare", "sabun muka", w=0.8),
    ],
}  # fmt: skip

# merchant, description, first month, last month (None = active), price steps, day
SUBSCRIPTIONS = (
    ("Spotify", "Spotify Premium", "2023-10", None,
     (("2023-10", 55_000), ("2025-01", 59_000)), 3),
    ("Netflix", "Netflix subscription", "2023-10", "2025-05",
     (("2023-10", 186_000),), 8),
    ("YouTube", "YouTube Premium", "2024-03", None,
     (("2024-03", 59_000), ("2025-07", 68_000)), 12),
    ("iCloud", "iCloud storage", "2023-10", None, (("2023-10", 15_000),), 15),
    ("Disney Hotstar", "Disney Hotstar plan", "2024-06", "2024-09",
     (("2024-06", 39_000),), 20),
    ("ChatGPT", "ChatGPT subscription", "2025-02", None, (("2025-02", 340_000),), 5),
)  # fmt: skip


# ---------- text and number helpers ----------
def describe(rng: random.Random, merchant: str, item: str = "") -> str:
    """One merchant/item rendered in a casual or bank/e-wallet style."""
    n = rng.randint(100, 9999)
    city = rng.choice(CITIES)
    style = rng.choices(range(6), (28, 22, 18, 10, 12, 10))[0]
    if style == 0 and item:
        return f"{item} di {merchant}"
    if style == 1 and item:
        return f"{merchant} {item}"
    if style == 2:
        return f"QRIS {merchant.upper()} {city}"
    if style == 3:
        return f"KARTU DEBIT {merchant.upper()} {n}"
    if style == 4:
        return f"{rng.choice(EWALLETS)} {merchant}"
    return f"{merchant} #{n}"


def rupiah(value: float, step: int = 500) -> int:
    return max(step, round(value / step) * step)


def overlap_days(a0: dt.date, a1: dt.date, b0: dt.date, b1: dt.date) -> int:
    return max(0, (min(a1, b1) - max(a0, b0)).days + 1)


def month_bounds(year: int, month: int) -> tuple[dt.date, dt.date]:
    return dt.date(year, month, 1), dt.date(
        year, month, calendar.monthrange(year, month)[1]
    )


def ramadan_fraction(year: int, month: int) -> float:
    first, last = month_bounds(year, month)
    one = dt.timedelta(days=1)
    inside = sum(overlap_days(first, last, e - 29 * one, e - one) for e in EID_AL_FITR)
    return inside / ((last - first).days + 1)


def in_eid_window(year: int, month: int) -> bool:
    first, last = month_bounds(year, month)
    return any(
        overlap_days(first, last, e - dt.timedelta(days=21), e) > 0 for e in EID_AL_FITR
    )


def month_list(end: str, n: int) -> list[tuple[int, int]]:
    year, month = (int(p) for p in end.split("-"))
    stop = year * 12 + month - 1
    return [(i // 12, i % 12 + 1) for i in range(stop - n + 1, stop + 1)]


def salary_for(year: int) -> int:
    return int(7_500_000 * 1.06 ** (year - 2023) / 50_000) * 50_000


def rent_for(ym: str) -> int:
    if ym < "2024-11":
        return 1_800_000
    return 1_950_000 if ym < "2025-11" else 2_100_000


# ---------- generation ----------
def generate(
    end_month: str,
    months: int = DEFAULT_MONTHS,
    seed: int = SEED,
    noise: float = 0.05,
    today: dt.date | None = None,
) -> list[Txn]:
    """Deterministic ledger for `months` months ending at `end_month` ('YYYY-MM').

    Transactions dated after `today` are dropped (the current month is partial).
    """
    rng = random.Random(seed)
    out: list[Txn] = []
    for i, (year, month) in enumerate(month_list(end_month, months)):
        out.extend(_month(rng, year, month, i))
    out = _add_generic_noise(rng, out, noise)
    if today is not None:
        out = [t for t in out if t.date <= today]
    return sorted(out, key=lambda t: (t.date, t.type, t.category, t.description))


def _month(rng: random.Random, year: int, month: int, i: int) -> list[Txn]:
    ym = f"{year:04d}-{month:02d}"
    dim = calendar.monthrange(year, month)[1]
    ram = ramadan_fraction(year, month)
    drift = 1 + INFLATION * i / 12
    dec = month == 12
    eid = [e for e in EID_AL_FITR if (e.year, e.month) == (year, month)]
    shop_scale = 1.8 if in_eid_window(year, month) else 1.0
    out: list[Txn] = []

    def day() -> dt.date:
        return dt.date(year, month, rng.randint(1, dim))

    def fixed(d: int) -> dt.date:
        return dt.date(year, month, min(d, dim))

    def buy(cat: str, spot: Spot, d: dt.date, scale: float = 1.0) -> None:
        mid = spot.low + (spot.high - spot.low) * 0.35
        amount = rupiah(rng.triangular(spot.low, spot.high, mid) * scale * drift)
        item = rng.choice(spot.items) if spot.items else ""
        out.append(Txn(d, "expense", cat, describe(rng, spot.merchant, item), amount))

    def pick(cat: str, n: int, scale: float = 1.0) -> None:
        spots = SPOTS[cat]
        weights = [s.weight for s in spots]
        for _ in range(n):
            buy(cat, rng.choices(spots, weights)[0], day(), scale)

    def other(item: str, merchant: str, low: int, high: int, d: dt.date) -> None:
        amount = rupiah(rng.uniform(low, high), 5_000)
        out.append(Txn(d, "expense", "Other", describe(rng, merchant, item), amount))

    # --- expenses ---
    pick("Groceries", rng.randint(5, 8), 1 + 0.3 * ram)
    n_dining = round(rng.randint(11, 18) * (1 + 0.2 * ram) * (1.2 if dec else 1.0))
    pick("Dining/Coffee", n_dining, 1 + 0.25 * ram + (0.15 if dec else 0.0))
    pick("Transportation", rng.randint(12, 19))
    if eid:  # mudik tickets, there and back
        for d in (eid[0] - dt.timedelta(days=5), eid[0] + dt.timedelta(days=4)):
            out.append(
                Txn(
                    d,
                    "expense",
                    "Transportation",
                    describe(rng, "KAI Access", "tiket kereta mudik"),
                    rupiah(rng.uniform(450_000, 1_100_000) * drift),
                )
            )
    elif dec and rng.random() < 0.4:
        out.append(Txn(day(), "expense", "Transportation",
                       describe(rng, "KAI Access", "tiket kereta liburan"),
                       rupiah(rng.uniform(250_000, 700_000) * drift)))  # fmt: skip
    pick("Utilities", rng.randint(3, 5))
    out.append(Txn(fixed(rng.randint(1, 3)), "expense", "Housing",
                   describe(rng, "Bu Ratna", f"bayar kos bulan {MONTHS_ID[month - 1]}"),
                   rent_for(ym)))  # fmt: skip
    if rng.random() < 0.08:
        out.append(Txn(day(), "expense", "Housing",
                       describe(rng, "Tukang AC", "servis AC kamar"),
                       rupiah(rng.uniform(100_000, 400_000), 5_000)))  # fmt: skip
    pick("Healthcare", rng.choices((0, 1, 2, 3), (25, 40, 25, 10))[0])
    pick(
        "Education",
        rng.choices((0, 1, 2), (45, 40, 15))[0] + (1 if month in (1, 7, 8) else 0),
    )
    pick("Entertainment", rng.choices((1, 2, 3, 4, 5), (15, 30, 30, 15, 10))[0])
    if rng.random() < (0.15 if month in (6, 12) else 0.06):
        out.append(
            Txn(
                day(),
                "expense",
                "Entertainment",
                describe(rng, "Tiket.com", "tiket konser"),
                rupiah(rng.uniform(300_000, 1_500_000) * drift, 5_000),
            )
        )
    pick("Shopping", rng.randint(1, 3), shop_scale)
    if month in (11, 12):  # Harbolnas 11.11 / 12.12
        spots = [s for s in SPOTS["Shopping"] if s.merchant in ("Shopee", "Tokopedia")]
        for _ in range(2):
            buy("Shopping", rng.choice(spots), dt.date(year, month, month), 1.4)
    for _merchant, name, first, last, steps, d in SUBSCRIPTIONS:
        if ym >= first and (last is None or ym <= last):
            price = [p for start, p in steps if start <= ym][-1]
            out.append(Txn(fixed(d), "expense", "Subscriptions",
                           describe(rng, name), price))  # fmt: skip
    # Other: family support, admin fees, cash, charity, gifts
    other("kirim uang bulanan", "Ibu", 400_000, 800_000, fixed(rng.randint(26, 28)))
    for _ in range(rng.randint(1, 3)):
        out.append(
            Txn(
                day(),
                "expense",
                "Other",
                describe(rng, "Biaya admin", "transfer"),
                rupiah(rng.uniform(2_500, 6_500), 500),
            )
        )
    if rng.random() < 0.4:
        other("tarik tunai", "ATM BCA", 100_000, 1_000_000, day())
    n_charity = rng.randint(2, 4) if ram > 0.3 else rng.randint(0, 2)
    for _ in range(n_charity):
        other("infaq", "Masjid", 20_000, 200_000, day())
    if rng.random() < 0.25:
        other("kado ulang tahun teman", "Toko Kado", 100_000, 400_000, day())
    if rng.random() < 0.30:
        other("patungan", "Teman", 50_000, 300_000, day())
    if eid:
        other("zakat fitrah", "BAZNAS", 45_000, 50_000, eid[0] - dt.timedelta(days=3))
        for _ in range(2):
            other("angpao Lebaran keponakan", "Keluarga", 500_000, 1_500_000,
                  eid[0] + dt.timedelta(days=rng.randint(0, 3)))  # fmt: skip

    # --- income ---
    salary = salary_for(year)
    out.append(Txn(fixed(25), "income", "Salary",
                   rng.choice((f"Gaji bulan {MONTHS_ID[month - 1]}", "Payroll deposit",
                               "Transfer gaji PT Maju Jaya", "Monthly salary")),
                   salary))  # fmt: skip
    for e in EID_AL_FITR:  # THR is paid about two weeks before Eid
        thr = e - dt.timedelta(days=14)
        if (thr.year, thr.month) == (year, month):
            out.append(Txn(thr, "income", "Salary", "THR Lebaran", salary))
    if dec and rng.random() < 0.7:
        out.append(Txn(fixed(28), "income", "Salary", "Bonus akhir tahun",
                       rupiah(salary * rng.choice((0.5, 1.0)), 50_000)))  # fmt: skip
    if rng.random() < 0.6:
        for _ in range(1 + (rng.random() < 0.25)):
            out.append(
                Txn(
                    day(),
                    "income",
                    "Freelance",
                    rng.choice(
                        (
                            "Pembayaran proyek desain logo",
                            "Invoice klien",
                            "Fee freelance web",
                            "Jasa edit video",
                            "Ngajar privat",
                            "Honor narasumber",
                        )
                    ),
                    rupiah(rng.uniform(500_000, 3_000_000), 50_000),
                )
            )
    if month % 3 == 0:
        out.append(Txn(day(), "income", "Investment",
                       rng.choice(("Dividen BBCA", "Bagi hasil reksa dana Bibit",
                                   "Bunga deposito", "Kupon SBN ORI")),
                       rupiah(rng.uniform(80_000, 350_000), 5_000)))  # fmt: skip
    if rng.random() < 0.35:
        out.append(Txn(day(), "income", "Other",
                       rng.choice(("Cashback ShopeePay", "Jual barang bekas",
                                   "Angpao", "Refund Tokopedia")),
                       rupiah(rng.uniform(20_000, 400_000), 5_000)))  # fmt: skip
    return out


def _add_generic_noise(rng: random.Random, txns: list[Txn], rate: float) -> list[Txn]:
    """Replace some descriptions with generic ones ("POS 8431"); labels stay."""
    keep = {"Housing", "Subscriptions"}
    result: list[Txn] = []
    for t in txns:
        if t.type == "expense" and t.category not in keep and rng.random() < rate:
            text = rng.choice(GENERIC).format(n=rng.randint(1000, 9999))
            t = Txn(t.date, t.type, t.category, text, t.amount)
        result.append(t)
    return result


# ---------- output ----------
def last_day_ok(today: dt.date) -> str:
    return f"{today.year:04d}-{today.month:02d}"


def summarize(txns: Sequence[Txn]) -> str:
    spend: dict[str, int] = defaultdict(int)
    earn: dict[str, int] = defaultdict(int)
    for t in txns:
        (spend if t.type == "expense" else earn)[f"{t.date:%Y-%m}"] += t.amount
    full = sorted(spend)[:-1]  # drop the partial current month
    values = [spend[m] for m in full] or [0]
    counts = Counter((t.type, t.category) for t in txns)
    lines = [
        f"{len(txns)} transactions, {txns[0].date} .. {txns[-1].date}",
        f"monthly expense (complete months): min Rp{min(values):,} "
        f"mean Rp{int(statistics.fmean(values)):,} max Rp{max(values):,}",
        f"mean monthly income: Rp{int(statistics.fmean(earn.values())):,}",
        "rows per category: "
        + ", ".join(f"{c}={n}" for (_, c), n in sorted(counts.items())),
    ]
    return "\n".join(lines)


def write_csv(txns: Sequence[Txn], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "type", "category", "description", "amount"])
        for t in txns:
            writer.writerow(
                [t.date.isoformat(), t.type, t.category, t.description, t.amount]
            )


def read_csv(path: Path) -> list[Txn]:
    """Read a ledger in write_csv's format (date,type,category,description,amount)."""
    with path.open(newline="", encoding="utf-8") as f:
        return [
            Txn(
                date=dt.date.fromisoformat(row["date"]),
                type=row["type"],
                category=row["category"],
                description=row["description"],
                amount=int(row["amount"]),
            )
            for row in csv.DictReader(f)
        ]


def post(txns: Sequence[Txn]) -> None:
    from app.scripts.seed_demo import call  # lazy: only needed when posting

    ids = {(c["type"], c["name"]): c["id"] for c in call("GET", "/categories")}
    missing = sorted({(t.type, t.category) for t in txns} - ids.keys())
    if missing:
        listed = ", ".join(f"{cat} ({kind})" for kind, cat in missing)
        sys.exit(f"Unknown categories (run python -m app.scripts.init_db): {listed}")
    for t in txns:
        call("POST", "/transactions", {
            "amount": t.amount,
            "type": t.type,
            "date": t.date.isoformat(),
            "description": t.description,
            "category_id": ids[t.type, t.category],
        })  # fmt: skip
    print(f"Posted {len(txns)} transactions.")


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--months", type=int, default=DEFAULT_MONTHS)
    p.add_argument("--seed", type=int, default=SEED)
    p.add_argument("--noise", type=float, default=0.05,
                   help="share of expenses given a generic description")  # fmt: skip
    p.add_argument("--csv", type=Path, help="also write the ledger to this CSV file")
    p.add_argument(
        "--from-csv",
        type=Path,
        help="read the ledger from a CSV file instead of generating",
    )
    p.add_argument("--dry-run", action="store_true", help="do not post to the API")
    args = p.parse_args(argv)

    if args.from_csv and args.csv:
        p.error("use --from-csv (read) or --csv (write), not both")

    today = dt.date.today()
    if args.from_csv:
        txns = read_csv(args.from_csv)
    else:
        txns = generate(last_day_ok(today), args.months, args.seed, args.noise, today)
    print(summarize(txns))
    if args.csv:
        write_csv(txns, args.csv)
        print(f"Wrote {args.csv}")
    if not args.dry_run:
        print("Posting to the API (use a fresh database: delete data/finance.db, "
              "then python -m app.scripts.init_db)...")  # fmt: skip
        post(txns)
    return 0


if __name__ == "__main__":
    sys.exit(main())
