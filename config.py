"""All Galla Credit constants. Every number on a slide must come from here (see print_demo_numbers)."""

SEED = 42

# --- Loan contract ---------------------------------------------------------
INTEREST_PA = 0.24            # nominal, daily reducing balance (not "APR": KFS APR adds the fee)
PROCESSING_FEE_PCT = 0.02     # placeholder, used for the KFS APR
TENURE_DAYS = 365
REQUESTED_DEFAULT = 200_000

# --- Limit engine (§4) -----------------------------------------------------
HOLDBACK = 0.20               # share of conservative (P40) Paytm QR level that can go to repayment
MARGIN = 0.12                 # net margin on total sales, covers operating costs (affordability check)
DIGITAL_SHARE_PRIOR = {"kirana": 0.6, "food": 0.4}   # assumption; AA data replaces it when consented
POLICY_CAP_MONTHS = 2.0       # limit ≤ 2 × monthly avg QR
TODAY_RULE_MONTHS = 1.5       # assumed proxy for today's rule-based limit
ROUND_TO = 5_000
MIN_LOAN = 25_000
BUREAU_CUTOFF = 650
MIN_VINTAGE_DAYS = 180
STACKING_MAX_LOANS = 2        # decline if ≥ 2 other active daily-EDI loans
STACKING_MAX_INQUIRIES = 3    # decline if ≥ 3 credit inquiries in 30 days

# --- Repayment engine (§5) -------------------------------------------------
FLOOR_MULT = 0.25             # daily due ≥ 0.25 × reference EDI
CAP_MULT = 2.0                # daily due ≤ 2 × reference EDI
W_MIN, W_MAX = 0.25, 2.0      # income-index clip
K_EDI = 30                    # max deferral: lag behind fixed path ≤ 30 × EDI (~one month; 10 ran out mid-monsoon)
WINDOW_CLOSE_DAYS = 60        # no deferral in the last 60 days
REPLAN_DAYS = 7               # dues re-planned weekly, published T−1
SWEEP_CAP = 0.5               # never take more than 50% of a day's Paytm settlement
POST_MATURITY_DAYS = 90       # keep collecting overdue for loss measurement
PCT_SETTLEMENT = None         # MCA arm: None = set per merchant so expected take ≈ EDI

# --- Labels (§2.7) ---------------------------------------------------------
DPD_EVENT = 30                # SMA-1 entry
DPD_EARLY = 7

# --- Behavioural hazard (§2.6) ---------------------------------------------
SQUEEZE_WINDOW = 14
SQUEEZE_MIN = 6               # squeeze days in window before hazard starts
HAZARD_BASE = 0.006           # daily event probability at full squeeze
HAZARD_MULT = 1.0             # sensitivity sweep: 0, 0.5, 1, 2
DODGE_SHARE = 0.7             # on a "dodge" event, this share of future Paytm QR moves to other QRs
P_DODGE = 0.6                 # else closure
STRATEGIC_DODGE = 0.9         # strategic defaulter moves this share of Paytm QR and revokes AutoPay

# --- Synthetic world (§2) --------------------------------------------------
N_MERCHANTS = 2000
N_DAYS = 900
ORIGIN_RANGE = (300, 480)
START_DATE = "2024-01-01"
AA_CONSENT_SHARE = 0.30
FIXED_COST_SHARE = (0.25, 0.45)  # rent/wages share of running costs: doesn't fall with a bad month
BUFFER_DAYS = 4               # cash cushion kept in the business (days of costs); the rest goes home

# --- Risk bands (§6.5) -----------------------------------------------------
BAND_MEDIUM = 40
BAND_HIGH = 70
ALERT_RATE_MEDIUM = 0.10      # share of performing reference snapshots scoring Medium or above
ALERT_RATE_HIGH = 0.03        # share scoring High (sets monitoring workload)
RISK_HORIZON = 90             # label: first DPD >= 30 within the next 90 days (30 was ~impossible from DPD 0)
OOT_CUTOFF_DAY = 600          # train on snapshots dated before (2025-08-23); test after cutoff + purge
OOT_PURGE = 30
# Signal-type rules (§6.7), evaluated when Paytm QR (28d) is >= 25% below its 90-day-before-loan level
SIGNAL_DROP = 0.25
SIGNAL_YOY_MIN = 0.88         # drop is "expected" if Paytm QR (28d) is >= 88% of the same 28 days last year
SIGNAL_TICKET_STEADY = 0.08   # |avg ticket 28d / pre-loan − 1| within this = steady
SIGNAL_AA_STABLE = 0.10       # AA credits >= 90% of the same period last year = total income stable

# --- Business placeholders (§7.3) — hypothetical, never Paytm's real economics
SOURCING_FEE = 0.02
COLLECTION_FEE = 0.005
DLG_CAP = 0.05
REVIEW_COST_PER_ALERT = 150
TECH_COST_PER_LOAN = 100

DEMO_MERCHANT = "M0000"
