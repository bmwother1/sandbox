"""The tradable universe and the words that masquerade as tickers.

Two jobs:

1. Decide whether a candidate symbol is a real, tradable US equity.
2. Know which of those symbols are also ordinary English words, because that is
   the single largest source of garbage in any social-media stock scanner. A
   scanner without this file reports that /r/investing is extremely bullish on
   ``IT``, ``ALL``, ``ARE``, ``ONE`` and ``CEO``.
"""

from __future__ import annotations

import csv
import logging
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

# Symbols that are also common English words, chat slang, or finance jargon.
# A bare mention of one of these is presumed to be the word unless the
# surrounding text supplies financial context (see nlp/tickers.py). They are NOT
# removed from the universe: "$AI" and "puts on OPEN" are perfectly real, and
# throwing the symbol away entirely would blind the scanner to genuine runners.
AMBIGUOUS_SYMBOLS: frozenset[str] = frozenset(
    """
    A AA AB ABC ADD AG AI ALL AM AN ANY APP AR ARE AS AT AV B BE BEST BIG BIT BS BUY
    BY C CAN CAR CASH CAT CEO CFO CO COST COVER D DD DE DO DOWN E EAT EDU EOD EPS EV
    EVER F FAST FAT FEW FIX FLY FOR FOUR FREE FUN FUND G GAIN GO GOOD GOT GREEN GROW
    H HAS HAT HE HEAR HELP HI HIGH HIT HOLD HOME HOPE HOT HOUR HUGE I IF IN INFO IT
    ITS J JOB K KEY KID KING L LAB LAND LAST LEAP LEG LIFE LIKE LINE LIVE LOAN LONG
    LOOK LOSE LOSS LOT LOVE LOW M MAN MANY MAX ME MEET MEN MIN MIX MOM MOON MORE
    MOST MOVE MUCH MUST MY N NAME NEAR NEED NET NEW NEWS NEXT NICE NO NOK NOT NOW
    NUM O OF OFF OI OK OLD ON ONE ONLY OPEN OR OTC OUR OUT OVER OWN P PAY PEAK PICK
    PLAN PLAY PLUS POST PRO PT PUMP PUT R REAL RED RH RIDE RIGHT RISE RISK ROI RUN S
    SAFE SAID SAME SAVE SEE SELL SEND SET SHOP SHORT SI SIGN SIT SIZE SO SOFT SOLD
    SOME SOON SPY STAY STEP STOP SUM SURE T TA TAKE TALK TAP TAX TEAM TELL TEN THAN
    THE THEM THEY THIS TIME TIP TO TOO TOP TOWN TRUE TRY TWO U UK UP UPS US USA
    V VERY VIEW W WAIT WALK WANT WAR WAY WE WEEK WELL WENT WHAT WHEN WHO WHY WILL WIN
    WISH WON WORK WOW X Y YEAR YES YET YOU YOUR Z ZERO
    """.split()
)

# Non-symbol uppercase tokens that appear constantly in finance chat and must
# never resolve to a ticker even with context present. These are not in any
# exchange listing, so they only matter as a fast pre-filter.
HARD_STOPWORDS: frozenset[str] = frozenset(
    """
    ATH ATM BTFD CAGR CPI DCA DTE EBIT EBITDA EOW ETF FAANG FD FDA FOMO FOMC FUD GDP
    HODL IMO IMHO IPO IRA IRL IV ITM JPOW LEAPS LFG LMAO LOL NFA NGL NYSE OTM PE
    PEG PSA QE QQQ RIP ROTH RSI SEC SPAC TBH TIL TLDR TTM USD WSB YOLO YOY YTD
    """.split()
)


@dataclass(frozen=True, slots=True)
class Security:
    symbol: str
    name: str
    exchange: str = ""
    sector: str = ""


class Universe:
    """Symbol lookup with normalization and ambiguity awareness."""

    def __init__(self, securities: dict[str, Security]) -> None:
        self._by_symbol = securities
        # Company-name index for the "nobody wrote the ticker" case: retail
        # posts routinely say "Palantir" or "Rocket Lab" without ever typing the
        # symbol, and those mentions are exactly as informative.
        self._by_name: dict[str, str] = {}
        for sec in securities.values():
            for key in _name_keys(sec.name):
                if len(key) >= 4:
                    self._by_name.setdefault(key, sec.symbol)

    def __len__(self) -> int:
        return len(self._by_symbol)

    def __contains__(self, symbol: str) -> bool:
        return symbol.upper() in self._by_symbol

    def get(self, symbol: str) -> Security | None:
        return self._by_symbol.get(symbol.upper())

    def symbols(self) -> frozenset[str]:
        return frozenset(self._by_symbol)

    def resolve_name(self, phrase: str) -> str | None:
        for key in _name_keys(phrase):
            hit = self._by_name.get(key)
            if hit:
                return hit
        return None

    def name_keys(self) -> dict[str, str]:
        return dict(self._by_name)

    def is_ambiguous(self, symbol: str) -> bool:
        return symbol.upper() in AMBIGUOUS_SYMBOLS

    @classmethod
    def from_csv(cls, path: Path) -> Universe:
        """Load a universe from CSV with a `symbol` column.

        Optional columns: name, exchange, sector. This is the hook for pointing
        the screener at a full exchange listing (Nasdaq Trader's nasdaqlisted /
        otherlisted files, or any broker export) instead of the bundled subset.
        """
        secs: dict[str, Security] = {}
        with open(path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                sym = (row.get("symbol") or row.get("Symbol") or "").strip().upper()
                if not sym or not _plausible_symbol(sym):
                    continue
                secs[sym] = Security(
                    symbol=sym,
                    name=(row.get("name") or row.get("Name") or "").strip(),
                    exchange=(row.get("exchange") or row.get("Exchange") or "").strip(),
                    sector=(row.get("sector") or row.get("Sector") or "").strip(),
                )
        log.info("loaded %d securities from %s", len(secs), path)
        return cls(secs)

    @classmethod
    def bundled(cls) -> Universe:
        """The built-in universe, so the tool works with zero setup.

        It is a curated liquid subset, not the whole market. Point `--universe`
        at a full listing file for production use; the scanner will then pick up
        the genuinely obscure small caps, which is where most of the upside in
        this strategy lives.
        """
        secs: dict[str, Security] = {}
        for line in _BUNDLED.strip().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split("|")]
            sym = parts[0].upper()
            secs[sym] = Security(
                symbol=sym,
                name=parts[1] if len(parts) > 1 else "",
                exchange=parts[2] if len(parts) > 2 else "",
                sector=parts[3] if len(parts) > 3 else "",
            )
        return cls(secs)


def _plausible_symbol(sym: str) -> bool:
    """Shape test for a US equity symbol: 1-5 letters, optional class suffix."""
    core = sym.split(".")[0].split("-")[0]
    return 1 <= len(core) <= 5 and core.isalpha()


def _name_key(name: str) -> str:
    """Normalize a company name for matching prose mentions.

    Strips the corporate-suffix noise so "Palantir Technologies Inc." and a
    Reddit comment saying "palantir" land on the same key.
    """
    drop = {
        "inc", "incorporated", "corp", "corporation", "co", "company", "ltd",
        "limited", "plc", "holdings", "holding", "group", "the", "sa", "nv",
        "ag", "class", "common", "stock", "technologies", "technology", "tech",
        "systems", "solutions", "international", "industries", "enterprises",
        "pharmaceuticals", "pharma", "therapeutics", "biosciences", "labs",
        "laboratories", "resources", "partners", "trust", "reit", "usa", "us",
        "america", "american", "global", "worldwide", "platforms", "brands",
        "motors", "energy", "financial", "communications", "entertainment",
    }
    words = [w for w in "".join(c if c.isalnum() or c.isspace() else " " for c in name.lower()).split()]
    kept = [w for w in words if w not in drop]
    return "".join(kept or words)


def _name_keys(name: str) -> list[str]:
    """All keys a company name should be findable under.

    The full stripped key plus a leading-two-words key, because listings carry
    qualifiers that people never say out loud: the filing says "Rocket Lab USA"
    and every post says "Rocket Lab".
    """
    words = [w for w in "".join(c if c.isalnum() or c.isspace() else " " for c in name.lower()).split()]
    drop_check = _name_key(name)
    keys = [drop_check]
    significant = [w for w in words if _name_key(w) == w.replace(" ", "") and w not in ("the",)]
    if len(significant) > 2:
        keys.append("".join(significant[:2]))
    if len(words) > 2:
        keys.append("".join(words[:2]))
    # A distinctive single leading word: listings append qualifiers ("SoundHound
    # AI", "Nebius Group") that posts drop. Six characters is the threshold at
    # which a lone word is specific enough not to collide.
    if len(words) >= 2 and len(words[0]) >= 6:
        keys.append(words[0])
    seen: set[str] = set()
    return [k for k in keys if k and not (k in seen or seen.add(k))]


# Format: SYMBOL | Name | Exchange | Sector
_BUNDLED = """
AAPL|Apple Inc|NASDAQ|Technology
MSFT|Microsoft Corp|NASDAQ|Technology
NVDA|NVIDIA Corp|NASDAQ|Technology
AMZN|Amazon.com Inc|NASDAQ|Consumer Discretionary
GOOGL|Alphabet Inc|NASDAQ|Communication Services
META|Meta Platforms Inc|NASDAQ|Communication Services
TSLA|Tesla Inc|NASDAQ|Consumer Discretionary
AVGO|Broadcom Inc|NASDAQ|Technology
AMD|Advanced Micro Devices|NASDAQ|Technology
INTC|Intel Corp|NASDAQ|Technology
MU|Micron Technology|NASDAQ|Technology
QCOM|Qualcomm Inc|NASDAQ|Technology
TXN|Texas Instruments|NASDAQ|Technology
ARM|Arm Holdings|NASDAQ|Technology
SMCI|Super Micro Computer|NASDAQ|Technology
DELL|Dell Technologies|NYSE|Technology
WDC|Western Digital|NASDAQ|Technology
STX|Seagate Technology|NASDAQ|Technology
MRVL|Marvell Technology|NASDAQ|Technology
ON|ON Semiconductor|NASDAQ|Technology
SWKS|Skyworks Solutions|NASDAQ|Technology
QRVO|Qorvo Inc|NASDAQ|Technology
LSCC|Lattice Semiconductor|NASDAQ|Technology
AMBA|Ambarella Inc|NASDAQ|Technology
CRDO|Credo Technology|NASDAQ|Technology
ALAB|Astera Labs|NASDAQ|Technology
NVTS|Navitas Semiconductor|NASDAQ|Technology
WOLF|Wolfspeed Inc|NYSE|Technology
INDI|indie Semiconductor|NASDAQ|Technology
AEHR|Aehr Test Systems|NASDAQ|Technology
ACLS|Axcelis Technologies|NASDAQ|Technology
UCTT|Ultra Clean Holdings|NASDAQ|Technology
PLAB|Photronics Inc|NASDAQ|Technology
COHU|Cohu Inc|NASDAQ|Technology
ASML|ASML Holding|NASDAQ|Technology
TSM|Taiwan Semiconductor|NYSE|Technology
PLTR|Palantir Technologies|NASDAQ|Technology
SNOW|Snowflake Inc|NYSE|Technology
CRM|Salesforce Inc|NYSE|Technology
ORCL|Oracle Corp|NYSE|Technology
IBM|IBM Corp|NYSE|Technology
NOW|ServiceNow Inc|NYSE|Technology
PANW|Palo Alto Networks|NASDAQ|Technology
CRWD|CrowdStrike Holdings|NASDAQ|Technology
ZS|Zscaler Inc|NASDAQ|Technology
S|SentinelOne Inc|NYSE|Technology
OKTA|Okta Inc|NASDAQ|Technology
NET|Cloudflare Inc|NYSE|Technology
DDOG|Datadog Inc|NASDAQ|Technology
MDB|MongoDB Inc|NASDAQ|Technology
ESTC|Elastic NV|NYSE|Technology
CFLT|Confluent Inc|NASDAQ|Technology
GTLB|GitLab Inc|NASDAQ|Technology
TEAM|Atlassian Corp|NASDAQ|Technology
ZM|Zoom Video|NASDAQ|Technology
DOCU|DocuSign Inc|NASDAQ|Technology
TWLO|Twilio Inc|NYSE|Technology
SHOP|Shopify Inc|NYSE|Technology
SQ|Block Inc|NYSE|Technology
PYPL|PayPal Holdings|NASDAQ|Technology
SOFI|SoFi Technologies|NASDAQ|Financials
AFRM|Affirm Holdings|NASDAQ|Financials
UPST|Upstart Holdings|NASDAQ|Financials
LC|LendingClub Corp|NYSE|Financials
HOOD|Robinhood Markets|NASDAQ|Financials
COIN|Coinbase Global|NASDAQ|Financials
MSTR|MicroStrategy Inc|NASDAQ|Technology
MARA|Marathon Digital|NASDAQ|Financials
RIOT|Riot Platforms|NASDAQ|Financials
CLSK|CleanSpark Inc|NASDAQ|Financials
HUT|Hut 8 Corp|NASDAQ|Financials
BITF|Bitfarms Ltd|NASDAQ|Financials
CIFR|Cipher Mining|NASDAQ|Financials
WULF|TeraWulf Inc|NASDAQ|Financials
IREN|IREN Ltd|NASDAQ|Financials
CORZ|Core Scientific|NASDAQ|Financials
GME|GameStop Corp|NYSE|Consumer Discretionary
AMC|AMC Entertainment|NYSE|Communication Services
BB|BlackBerry Ltd|NYSE|Technology
NOK|Nokia Corp|NYSE|Technology
BBBY|Bed Bath Beyond|NASDAQ|Consumer Discretionary
KOSS|Koss Corp|NASDAQ|Consumer Discretionary
EXPR|Express Inc|NYSE|Consumer Discretionary
CLOV|Clover Health|NASDAQ|Health Care
WISH|ContextLogic Inc|NASDAQ|Consumer Discretionary
SPCE|Virgin Galactic|NYSE|Industrials
RKT|Rocket Companies|NYSE|Financials
ATER|Aterian Inc|NASDAQ|Consumer Discretionary
BBIG|Vinco Ventures|NASDAQ|Communication Services
PROG|Progenity Inc|NASDAQ|Health Care
DWAC|Digital World Acq|NASDAQ|Financials
DJT|Trump Media|NASDAQ|Communication Services
PHUN|Phunware Inc|NASDAQ|Technology
MULN|Mullen Automotive|NASDAQ|Consumer Discretionary
NKLA|Nikola Corp|NASDAQ|Consumer Discretionary
RIDE|Lordstown Motors|NASDAQ|Consumer Discretionary
GOEV|Canoo Inc|NASDAQ|Consumer Discretionary
FFIE|Faraday Future|NASDAQ|Consumer Discretionary
WKHS|Workhorse Group|NASDAQ|Consumer Discretionary
HYZN|Hyzon Motors|NASDAQ|Industrials
RIVN|Rivian Automotive|NASDAQ|Consumer Discretionary
LCID|Lucid Group|NASDAQ|Consumer Discretionary
FSR|Fisker Inc|NYSE|Consumer Discretionary
NIO|NIO Inc|NYSE|Consumer Discretionary
XPEV|XPeng Inc|NYSE|Consumer Discretionary
LI|Li Auto Inc|NASDAQ|Consumer Discretionary
BYDDY|BYD Co Ltd|OTC|Consumer Discretionary
F|Ford Motor Co|NYSE|Consumer Discretionary
GM|General Motors|NYSE|Consumer Discretionary
RACE|Ferrari NV|NYSE|Consumer Discretionary
CHPT|ChargePoint Holdings|NYSE|Industrials
BLNK|Blink Charging|NASDAQ|Industrials
EVGO|EVgo Inc|NASDAQ|Utilities
PLUG|Plug Power Inc|NASDAQ|Industrials
FCEL|FuelCell Energy|NASDAQ|Industrials
BE|Bloom Energy|NYSE|Industrials
BLDP|Ballard Power|NASDAQ|Industrials
ENPH|Enphase Energy|NASDAQ|Technology
SEDG|SolarEdge Technologies|NASDAQ|Technology
FSLR|First Solar Inc|NASDAQ|Technology
RUN|Sunrun Inc|NASDAQ|Industrials
NOVA|Sunnova Energy|NYSE|Industrials
SPWR|SunPower Corp|NASDAQ|Technology
CSIQ|Canadian Solar|NASDAQ|Technology
JKS|JinkoSolar Holding|NYSE|Technology
ARRY|Array Technologies|NASDAQ|Industrials
SHLS|Shoals Technologies|NASDAQ|Industrials
OKLO|Oklo Inc|NYSE|Utilities
SMR|NuScale Power|NYSE|Utilities
LEU|Centrus Energy|NYSE|Energy
UEC|Uranium Energy|NYSE|Energy
CCJ|Cameco Corp|NYSE|Energy
DNN|Denison Mines|NYSE|Energy
NXE|NexGen Energy|NYSE|Energy
UUUU|Energy Fuels Inc|NYSE|Energy
VST|Vistra Corp|NYSE|Utilities
CEG|Constellation Energy|NASDAQ|Utilities
TLN|Talen Energy|NASDAQ|Utilities
NRG|NRG Energy Inc|NYSE|Utilities
GEV|GE Vernova|NYSE|Industrials
XOM|Exxon Mobil Corp|NYSE|Energy
CVX|Chevron Corp|NYSE|Energy
OXY|Occidental Petroleum|NYSE|Energy
COP|ConocoPhillips|NYSE|Energy
SLB|Schlumberger NV|NYSE|Energy
HAL|Halliburton Co|NYSE|Energy
DVN|Devon Energy|NYSE|Energy
FANG|Diamondback Energy|NASDAQ|Energy
AR|Antero Resources|NYSE|Energy
EQT|EQT Corp|NYSE|Energy
CHK|Chesapeake Energy|NASDAQ|Energy
TELL|Tellurian Inc|NYSE|Energy
NEXT|NextDecade Corp|NASDAQ|Energy
JPM|JPMorgan Chase|NYSE|Financials
BAC|Bank of America|NYSE|Financials
WFC|Wells Fargo|NYSE|Financials
GS|Goldman Sachs|NYSE|Financials
MS|Morgan Stanley|NYSE|Financials
C|Citigroup Inc|NYSE|Financials
SCHW|Charles Schwab|NYSE|Financials
BRK.B|Berkshire Hathaway|NYSE|Financials
V|Visa Inc|NYSE|Financials
MA|Mastercard Inc|NYSE|Financials
AXP|American Express|NYSE|Financials
NYCB|New York Community|NYSE|Financials
FRC|First Republic Bank|NYSE|Financials
SIVB|SVB Financial Group|NASDAQ|Financials
ZION|Zions Bancorp|NASDAQ|Financials
PACW|PacWest Bancorp|NASDAQ|Financials
JNJ|Johnson Johnson|NYSE|Health Care
LLY|Eli Lilly Co|NYSE|Health Care
PFE|Pfizer Inc|NYSE|Health Care
MRK|Merck Co|NYSE|Health Care
ABBV|AbbVie Inc|NYSE|Health Care
BMY|Bristol-Myers Squibb|NYSE|Health Care
AMGN|Amgen Inc|NASDAQ|Health Care
GILD|Gilead Sciences|NASDAQ|Health Care
BIIB|Biogen Inc|NASDAQ|Health Care
VRTX|Vertex Pharmaceuticals|NASDAQ|Health Care
REGN|Regeneron Pharma|NASDAQ|Health Care
MRNA|Moderna Inc|NASDAQ|Health Care
BNTX|BioNTech SE|NASDAQ|Health Care
NVAX|Novavax Inc|NASDAQ|Health Care
OCGN|Ocugen Inc|NASDAQ|Health Care
INO|Inovio Pharmaceuticals|NASDAQ|Health Care
SAVA|Cassava Sciences|NASDAQ|Health Care
AXSM|Axsome Therapeutics|NASDAQ|Health Care
KRTX|Karuna Therapeutics|NASDAQ|Health Care
SRPT|Sarepta Therapeutics|NASDAQ|Health Care
CRSP|CRISPR Therapeutics|NASDAQ|Health Care
NTLA|Intellia Therapeutics|NASDAQ|Health Care
BEAM|Beam Therapeutics|NASDAQ|Health Care
EDIT|Editas Medicine|NASDAQ|Health Care
VERV|Verve Therapeutics|NASDAQ|Health Care
RXRX|Recursion Pharma|NASDAQ|Health Care
TEM|Tempus AI|NASDAQ|Health Care
HIMS|Hims Hers Health|NYSE|Health Care
OSCR|Oscar Health|NYSE|Health Care
AI|C3.ai Inc|NYSE|Technology
UNH|UnitedHealth Group|NYSE|Health Care
CVS|CVS Health Corp|NYSE|Health Care
CI|Cigna Group|NYSE|Health Care
HUM|Humana Inc|NYSE|Health Care
ISRG|Intuitive Surgical|NASDAQ|Health Care
DXCM|DexCom Inc|NASDAQ|Health Care
PODD|Insulet Corp|NASDAQ|Health Care
ABT|Abbott Laboratories|NYSE|Health Care
TMO|Thermo Fisher|NYSE|Health Care
DHR|Danaher Corp|NYSE|Health Care
WMT|Walmart Inc|NYSE|Consumer Staples
COST|Costco Wholesale|NASDAQ|Consumer Staples
TGT|Target Corp|NYSE|Consumer Staples
KO|Coca-Cola Co|NYSE|Consumer Staples
PEP|PepsiCo Inc|NASDAQ|Consumer Staples
PG|Procter Gamble|NYSE|Consumer Staples
MCD|McDonalds Corp|NYSE|Consumer Discretionary
SBUX|Starbucks Corp|NASDAQ|Consumer Discretionary
CMG|Chipotle Mexican Grill|NYSE|Consumer Discretionary
NKE|Nike Inc|NYSE|Consumer Discretionary
LULU|Lululemon Athletica|NASDAQ|Consumer Discretionary
ONON|On Holding AG|NYSE|Consumer Discretionary
DECK|Deckers Outdoor|NYSE|Consumer Discretionary
CROX|Crocs Inc|NASDAQ|Consumer Discretionary
SKX|Skechers USA|NYSE|Consumer Discretionary
HD|Home Depot Inc|NYSE|Consumer Discretionary
LOW|Lowes Companies|NYSE|Consumer Discretionary
DIS|Walt Disney Co|NYSE|Communication Services
NFLX|Netflix Inc|NASDAQ|Communication Services
WBD|Warner Bros Discovery|NASDAQ|Communication Services
PARA|Paramount Global|NASDAQ|Communication Services
ROKU|Roku Inc|NASDAQ|Communication Services
SPOT|Spotify Technology|NYSE|Communication Services
SNAP|Snap Inc|NYSE|Communication Services
PINS|Pinterest Inc|NYSE|Communication Services
RDDT|Reddit Inc|NYSE|Communication Services
MTCH|Match Group Inc|NASDAQ|Communication Services
BMBL|Bumble Inc|NASDAQ|Communication Services
U|Unity Software|NYSE|Technology
RBLX|Roblox Corp|NYSE|Communication Services
EA|Electronic Arts|NASDAQ|Communication Services
TTWO|Take-Two Interactive|NASDAQ|Communication Services
DKNG|DraftKings Inc|NASDAQ|Consumer Discretionary
PENN|PENN Entertainment|NASDAQ|Consumer Discretionary
FUBO|FuboTV Inc|NYSE|Communication Services
UBER|Uber Technologies|NYSE|Industrials
LYFT|Lyft Inc|NASDAQ|Industrials
DASH|DoorDash Inc|NASDAQ|Consumer Discretionary
ABNB|Airbnb Inc|NASDAQ|Consumer Discretionary
BKNG|Booking Holdings|NASDAQ|Consumer Discretionary
EXPE|Expedia Group|NASDAQ|Consumer Discretionary
CCL|Carnival Corp|NYSE|Consumer Discretionary
RCL|Royal Caribbean|NYSE|Consumer Discretionary
NCLH|Norwegian Cruise|NYSE|Consumer Discretionary
AAL|American Airlines|NASDAQ|Industrials
DAL|Delta Air Lines|NYSE|Industrials
UAL|United Airlines|NASDAQ|Industrials
LUV|Southwest Airlines|NYSE|Industrials
JBLU|JetBlue Airways|NASDAQ|Industrials
SAVE|Spirit Airlines|NYSE|Industrials
BA|Boeing Co|NYSE|Industrials
LMT|Lockheed Martin|NYSE|Industrials
RTX|RTX Corp|NYSE|Industrials
NOC|Northrop Grumman|NYSE|Industrials
GD|General Dynamics|NYSE|Industrials
LHX|L3Harris Technologies|NYSE|Industrials
AVAV|AeroVironment Inc|NASDAQ|Industrials
KTOS|Kratos Defense|NASDAQ|Industrials
RKLB|Rocket Lab USA|NASDAQ|Industrials
ASTS|AST SpaceMobile|NASDAQ|Communication Services
LUNR|Intuitive Machines|NASDAQ|Industrials
RDW|Redwire Corp|NYSE|Industrials
PL|Planet Labs|NYSE|Industrials
BKSY|BlackSky Technology|NYSE|Industrials
SATS|EchoStar Corp|NASDAQ|Communication Services
IRDM|Iridium Communications|NASDAQ|Communication Services
GSAT|Globalstar Inc|NASDAQ|Communication Services
CAT|Caterpillar Inc|NYSE|Industrials
DE|Deere Co|NYSE|Industrials
GE|General Electric|NYSE|Industrials
HON|Honeywell International|NASDAQ|Industrials
MMM|3M Co|NYSE|Industrials
UPS|United Parcel Service|NYSE|Industrials
FDX|FedEx Corp|NYSE|Industrials
FCX|Freeport-McMoRan|NYSE|Materials
NEM|Newmont Corp|NYSE|Materials
GOLD|Barrick Gold Corp|NYSE|Materials
AEM|Agnico Eagle Mines|NYSE|Materials
HL|Hecla Mining Co|NYSE|Materials
CDE|Coeur Mining Inc|NYSE|Materials
AG|First Majestic Silver|NYSE|Materials
MP|MP Materials Corp|NYSE|Materials
ALB|Albemarle Corp|NYSE|Materials
LAC|Lithium Americas|NYSE|Materials
PLL|Piedmont Lithium|NASDAQ|Materials
SQM|Sociedad Quimica|NYSE|Materials
X|United States Steel|NYSE|Materials
CLF|Cleveland-Cliffs|NYSE|Materials
NUE|Nucor Corp|NYSE|Materials
AA|Alcoa Corp|NYSE|Materials
TROX|Tronox Holdings|NYSE|Materials
IONQ|IonQ Inc|NYSE|Technology
RGTI|Rigetti Computing|NASDAQ|Technology
QBTS|D-Wave Quantum|NYSE|Technology
QUBT|Quantum Computing|NASDAQ|Technology
ARQQ|Arqit Quantum|NASDAQ|Technology
BBAI|BigBear.ai Holdings|NYSE|Technology
SOUN|SoundHound AI|NASDAQ|Technology
AIQ|Global X AI ETF|NASDAQ|ETF
PATH|UiPath Inc|NYSE|Technology
VRT|Vertiv Holdings|NYSE|Industrials
ANET|Arista Networks|NYSE|Technology
CIEN|Ciena Corp|NYSE|Technology
LITE|Lumentum Holdings|NASDAQ|Technology
AAOI|Applied Optoelectronics|NASDAQ|Technology
POET|POET Technologies|NASDAQ|Technology
COHR|Coherent Corp|NYSE|Technology
FN|Fabrinet|NYSE|Technology
NBIS|Nebius Group|NASDAQ|Technology
CRWV|CoreWeave Inc|NASDAQ|Technology
APLD|Applied Digital|NASDAQ|Technology
DGII|Digi International|NASDAQ|Technology
SMTC|Semtech Corp|NASDAQ|Technology
TDC|Teradata Corp|NYSE|Technology
CVNA|Carvana Co|NYSE|Consumer Discretionary
OPEN|Opendoor Technologies|NASDAQ|Real Estate
COMP|Compass Inc|NYSE|Real Estate
Z|Zillow Group|NASDAQ|Real Estate
BYND|Beyond Meat Inc|NASDAQ|Consumer Staples
OTLY|Oatly Group AB|NASDAQ|Consumer Staples
TTCF|Tattooed Chef|NASDAQ|Consumer Staples
CELH|Celsius Holdings|NASDAQ|Consumer Staples
MNST|Monster Beverage|NASDAQ|Consumer Staples
KVUE|Kenvue Inc|NYSE|Consumer Staples
ELF|e.l.f. Beauty|NYSE|Consumer Staples
COTY|Coty Inc|NYSE|Consumer Staples
TLRY|Tilray Brands|NASDAQ|Health Care
CGC|Canopy Growth|NASDAQ|Health Care
ACB|Aurora Cannabis|NASDAQ|Health Care
SNDL|SNDL Inc|NASDAQ|Health Care
CRON|Cronos Group|NASDAQ|Health Care
SPY|SPDR S&P 500 ETF|NYSE|ETF
QQQ|Invesco QQQ Trust|NASDAQ|ETF
IWM|iShares Russell 2000|NYSE|ETF
DIA|SPDR Dow Jones ETF|NYSE|ETF
VXX|iPath VIX Futures|NYSE|ETF
UVXY|ProShares Ultra VIX|NYSE|ETF
SQQQ|ProShares UltraPro Short QQQ|NASDAQ|ETF
TQQQ|ProShares UltraPro QQQ|NASDAQ|ETF
SOXL|Direxion Semi Bull 3X|NYSE|ETF
SOXS|Direxion Semi Bear 3X|NYSE|ETF
ARKK|ARK Innovation ETF|NYSE|ETF
XLE|Energy Select SPDR|NYSE|ETF
XLF|Financial Select SPDR|NYSE|ETF
GLD|SPDR Gold Shares|NYSE|ETF
SLV|iShares Silver Trust|NYSE|ETF
USO|United States Oil Fund|NYSE|ETF
TLT|iShares 20+ Year Treasury|NASDAQ|ETF
"""
