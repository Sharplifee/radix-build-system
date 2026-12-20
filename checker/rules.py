"""Job 6 checker: fixed rules and weights. Change a list here, not in check.py."""
import re

CHECKER_VERSION = '1.0 (2026-12-20)'

# Fixed weights, out of 100. Hard checks fail the page on their own whatever the score.
WEIGHTS = {
    'loads': 10,        # 1
    'layout': 12,       # 2
    'theme': 10,        # 3
    'facts': 18,        # 4
    'filler': 10,       # 5
    'images': 8,        # 6
    'main_action': 7,   # 7
    'required': 10,     # 8
    'not_chain': 5,     # 9
    'look': 7,          # 10
    'a_b_differ': 3,    # 11
}
HARD = {'loads', 'layout', 'facts', 'filler', 'required', 'not_chain'}
# The theme check is soft for small contrast slips, but becomes a hard fail when the switch does nothing
# or a theme is unreadable (over a fifth of the text, or anything under 2:1): the switch is a required part.
PASS_SCORE = 70
assert sum(WEIGHTS.values()) == 100

FOOTER_LINE = 'site preview by williams & co™'
TRACK_ENDPOINT = 'functions/v1/radix-track'

# Notices other than Radix's own disclosure (cookie banners, consent boxes, extra tracking wording). Any hit is a hard fail.
# Radix's own disclosure line and footer link are removed from the text before this runs.
NOTICE_RX = re.compile(r'''(
    \b(accept|allow|uses?|using|decline|reject|manage|block)\s+(all\s+|our\s+|these\s+)?cookies\b | \bcookies?\s+(policy|settings|preferences|notice|banner|consent)\b |
    \bcookies\s+(to|for|help)\s+(improve|analy|track|measure|personali|understand|remember) |
    \bconsent\s+to\s+(the\s+)?(use|track|cookie|record|collect) | \bgdpr\b | \bccpa\b | \bprivacy\s+(notice|banner|choices)\b | \bdo\s+not\s+(sell|track)\b |
    \b(this|the)\s+(site|page|website)\s+(uses|records|tracks|measures|collects|logs)\b |
    \bwe\s+(record|collect|track|measure|log|monitor)\b[^.\n]{0,60}\b(visits?|usage|activity|clicks?|scrolling|analytics|behaviou?r|how\s+you)\b |
    \b(visits?|usage|activity)\s+(is|are|may\s+be)\s+(recorded|tracked|measured|logged|monitored)\b |
    \b(anonymous\s+)?(usage|visit)\s+(data|statistics|analytics)\b | \bsession\s+record | \bheat\s?maps?\b |
    \btracking\s+(notice|is\s+(on|used|active)|pixel|code|technolog) | \b(site|web|usage|visitor)\s+analytics\b
)''', re.I | re.X)

# Leftover filler. Any hit is a hard fail.
FILLER_RX = re.compile(r'''(
    \blorem\b | \bipsum\b | \bdolor\s+sit\b | \bplaceholder\b | \bsample\s+(text|business|page|copy)\b | \bdummy\s+text\b |
    \byour\s+(business|company|brand)\s+name\b | \bbusiness\s+name\s+here\b | \b(text|image|photo|title|heading)\s+goes\s+here\b |
    \binsert\s+(text|image|name|here)\b | \bcoming\s+soon\b | \bTODO\b | \bTBD\b | \bFIXME\b | \bxx+\b | \bxxx-xxx\b |
    \{\{[^}]*\}\} | \$\{[^}]*\} | \[object\s+Object\] | \bundefined\b | \bNaN\b | \bnull\b |
    example\.(com|org|net) | \b555-01\d\d\b | \(555\) | \blorempixel|placehold\.(co|it)|via\.placeholder|picsum\.photos|dummyimage\.com|placekitten
)''', re.X)          # case-sensitive on purpose for TODO/TBD/NaN/null/undefined; the word list is lowered where it matters
FILLER_RX_I = re.compile(r'\b(lorem|ipsum|placeholder|dummy text|sample text|coming soon|your business name|text goes here|image goes here)\b', re.I)

# Sites that refuse automated visitors: a 403/429 from these says nothing about the link.
BOT_WALL_HOSTS = re.compile(r'(^|\.)(facebook|instagram|tiktok|linkedin|yelp|x|twitter|pinterest|nextdoor|threads)\.(com|net)$|(^|\.)google\.[a-z.]+$|goo\.gl$|g\.page$', re.I)

# Big chains and franchises (Radix leads must be independent local businesses). Whole-word match on the name.
CHAINS = [
    "mcdonald's", 'mcdonalds', "ruth's chris", 'ruths chris', 'texas de brazil', 'fogo de chao', "p.f. chang's", 'cheesecake factory', 'red rock canyon grill', 'black bear diner', 'starbucks', 'subway', 'burger king', "wendy's", 'wendys', "arby's", 'taco bell', 'kfc', 'popeyes', "domino's", 'dominos',
    "papa john's", 'pizza hut', 'little caesars', 'chick-fil-a', 'chipotle', 'qdoba', 'panda express', 'five guys', 'in-n-out', 'smashburger', 'shake shack',
    'jimmy john', "jersey mike's", 'firehouse subs', 'dutch bros', 'dunkin', 'krispy kreme', 'einstein bros', 'panera', 'baskin', 'cold stone', 'dairy queen',
    'yogurtland', "menchie's", 'u-swirl', 'rocky mountain chocolate factory', 'tropical smoothie', 'smoothie king', 'jamba', 'swig', 'sodalicious', 'fiiz',
    'crumbl', 'insomnia cookies', 'nothing bundt cakes', 'dirty dough', 'kneaders', 'cafe rio', 'costa vida', 'bajio', 'cafe zupas', 'raising cane', 'wingstop',
    'buffalo wild wings', 'wingers', "mo' bettahs", 'mo bettahs', 'cupbop', 'del taco', 'sonic drive', "carl's jr", 'texas roadhouse', 'outback steakhouse', 'olive garden',
    "applebee's", "chili's", 'red robin', 'red lobster', "denny's", 'ihop', 'village inn', 'cracker barrel', 'golden corral', 'chuck-a-rama', 'teriyaki stix', 'arctic circle',
    'great clips', 'supercuts', 'sport clips', 'fantastic sams', 'cost cutters', 'drybar', "floyd's 99", 'sola salon', 'massage envy', 'hand & stone', 'hand and stone',
    'elements massage', 'massage heights', 'massage luxe', 'european wax center', 'waxing the city', 'hello sugar', 'amazing lash', 'the joint chiropractic', 'stretchlab',
    'orangetheory', 'planet fitness', 'anytime fitness', "gold's gym", 'crunch fitness', 'eos fitness', 'vasa fitness', '24 hour fitness', 'snap fitness', 'club pilates',
    'pure barre', 'yogasix', 'f45', 'cyclebar', 'jiffy lube', 'midas', 'meineke', 'firestone', 'big o tires', 'les schwab', 'discount tire', 'maaco', 'caliber collision',
    'gerber collision', 'service king', 'christian brothers automotive', 'valvoline', 'grease monkey', 'take 5 oil', 'autozone', "o'reilly auto", 'napa auto', 'pep boys',
    'aspen dental', 'western dental', 'clearchoice', 'pearle vision', 'lenscrafters', "america's best", 'ulta', 'sephora', 'sally beauty', 'walgreens', 'cvs', 'walmart',
    'target', 'costco', "smith's", 'harmons', "macey's", 'ace hardware', 'home depot', "lowe's", 'u-haul', 'public storage', 'extra space storage', 'the ups store',
    'fedex office', 'mattress firm', 'sleep number', 'verizon', 't-mobile', 'at&t', 'cricket wireless', 'boost mobile', 'gnc', 'vitamin shoppe', 'petco', 'petsmart',
    'banfield', 'vca animal', 'kumon', 'mathnasium', 'sylvan learning', 'huntington learning', 'code ninjas', 'goddard school', 'kindercare', 'primrose school',
    'molly maid', 'merry maids', 'servicemaster', 'servpro', 'chem-dry', 'stanley steemer', 'mr. rooter', 'roto-rooter', 'mr. electric', 'mosquito joe', 'trugreen',
    'weed man', 'two men and a truck', 'terminix', 'orkin', 'aptive', 'vivint', 'adt security', 'bath fitter', 're-bath', 'window world', 'renewal by andersen',
    'budget blinds', 'sherwin-williams', 'h&r block', 'jackson hewitt', 'liberty tax', 'state farm', 'allstate', 'farmers insurance', 'edward jones', 'keller williams',
    're/max', 'remax', 'coldwell banker', 'century 21', 'berkshire hathaway', 'exp realty', 'holiday inn', 'hampton inn', 'marriott', 'hilton', 'best western', 'motel 6',
    'super 8', 'la quinta', 'days inn', 'comfort inn', 'quality inn', 'red roof', 'extended stay', 'edible arrangements', '1-800-flowers', 'enterprise rent',
]
CHAIN_SIGNALS = re.compile(r'''(\bindependently\s+owned\s+and\s+operated\b | \bfranchis(e|ee|ing|or)\b | \bfind\s+a\s+location\b | \blocations?\s+nationwide\b |
    \b(over|more\s+than)\s+\d{2,}\s+locations\b | \b\d{2,}\s+locations\b | \bown\s+a\s+franchise\b | \bcorporate\s+(office|headquarters)\b)''', re.I | re.X)

CALIFORNIA_RX = re.compile(r'(,\s*CA\b\s*9\d{4}|,\s*CA\s*$|,\s*CA,|\bCalifornia\b)', re.I)

# Look check: fixed yes/no questions, with the answer a good page gives.
LOOK_QUESTIONS = [
    ('one_clear_headline', 'Is there one clear main headline near the top of the PC screenshot?', True),
    ('visibly_broken', 'Is anything visibly broken (overlapping text, a missing or broken picture, a cut-off element, an empty block, a layout that falls apart) in either screenshot?', False),
    ('finished_professional', 'Does it look like a finished, professional website a real business would be happy to own (not a wireframe or template)?', True),
    ('text_readable', 'Is all the text easy to read against what is behind it in both screenshots?', True),
    ('phone_layout_good', 'Does the phone screenshot look laid out for a phone (single column, nothing squashed or spilling off the side)?', True),
    ('placeholder_visible', 'Is there any placeholder, sample or lorem ipsum text, or a generic stock placeholder image?', False),
    ('pictures_ok', 'Are the pictures (if any) sharp and not stretched, squashed or badly cropped?', True),
]
VISION_MODELS = ['gemini-flash-lite-latest', 'gemini-3.5-flash-lite', 'gemini-2.5-flash-lite']  # lite models answer in ~5 s; the full flash model took 60-90 s (measured Dec 20)
# Gemini keys from Connor's saved keys list (credentials_registry ids), in order. 445 is reserved for Skipper and must never be used here.
GEMINI_KEY_IDS = [478, 479, 482, 483, 484, 485]
FORBIDDEN_KEY_IDS = {445}
