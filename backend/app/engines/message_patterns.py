import re
import unicodedata

from ..api.schemas import Indicator, MessageLanguage
from .evidence import signal, text

WORD = r"\w\u0900-\u0963\u0966-\u097f"


def phrases(pattern: str) -> re.Pattern[str]:
    # Include Devanagari combining marks in word boundaries, unlike regex \b.
    return re.compile(rf"(?<![{WORD}])(?:{pattern})(?![{WORD}])")


URGENT = phrases(
    r"urgent(?:ly)?|immediately|right now|act now|within \d{1,3} min(?:ute)?s?|"
    r"तुरंत|तुरन्त|फ़ौरन|फौरन|जल्दी|अभी|\d{1,3} मिनट के अंदर|turant|jaldi|abhi"
)
ACCOUNT_THREAT = phrases(
    r"account (?:will be |is |has been )?(?:suspended|blocked|locked|closed|frozen)|"
    r"(?:suspend|block|lock|close|freeze) your account|service (?:will be |is )?(?:suspended|disconnected)|"
    r"(?:खाता|अकाउंट|खाते) (?:को )?(?:बंद|ब्लॉक|निलंबित)|account (?:band|block|suspend)(?: ho(?:ga| jayega))?"
)
CREDENTIALS = (
    r"otp|one[- ]time (?:code|password)|verification code|recovery code|passcode|password|pin|login details|"
    r"\d{1,2}[- ]digit (?:code|otp|pin|passcode)|"
    r"(?:code|otp|pin|passcode) (?:(?:that )?you (?:received|got)|sent to (?:your|you)(?: phone)?)|"
    r"ओटीपी|ओ॰टी॰पी॰|पासवर्ड|पिन|सत्यापन कोड"
)
CREDENTIAL_MENTION = phrases(CREDENTIALS)
CREDENTIAL_REQUEST = phrases(
    r"(?:send|share|forward|give|provide|tell|reply with|read out|read back|read me) "
    r"(?:(?:me|us|the|your|this|a|an|new|current|received|\d{1,2}[- ]digit|bank|account|card|details|information|and) ){0,7}"
    rf"(?:{CREDENTIALS})|"
    rf"(?:{CREDENTIALS}) (?:(?:aaya hai|aaya|mila hai|mila) )?(?:(?:jo|woh|wo) )?"
    r"(?:(?:हमें|मुझे|mujhe|hamein|humein|तुरंत|तुरन्त|अभी|जल्दी|turant|jaldi|abhi) ){0,2}"
    r"(?:भेजें|भेजो|भेजिए|भेजना (?:होगा|है)|भेजनी होगी|बताएं|बताएँ|बताओ|बताइए|बताइये|बताना (?:होगा|है)|"
    r"शेयर करें|साझा करें|दे दें|"
    r"bhejo|bhejiye|bhej do|bhejna (?:hoga|hai)|bhejni hogi|batao|bataiye|bataye|bata do|batana (?:hoga|hai)|"
    r"share kar(?:o|en|iye)|send kar(?:o|iye)|confirm kar(?:o|e|ein|iye)|de do)"
)
PAYMENT_MENTION = phrases(
    r"pay|payments?|upi|fees?|charges?|deposit|transfer|भुगतान|फीस|फ़ीस|शुल्क|जमा|पैसे|राशि|paise|paisa|bhugtan|jama"
)
PAYMENT_REQUEST = phrases(
    r"please pay|pay (?:now|us|the|your|a|an|this|rs|inr|₹?\d+)|"
    r"(?:send|deposit|transfer) (?:the |your |us |me )?(?:money|funds|payment|amount|rs|inr|₹?\d+)|"
    r"(?:fee|deposit|payment|charge) (?:is )?(?:required|mandatory|due)|"
    r"(?:भुगतान|फीस|फ़ीस|शुल्क|राशि|पैसे) (?:का |को )?(?:करें|करो|भरें|जमा करें|जमा करो|भेजें|भेजो|देना होगा)|"
    r"(?:paise|paisa|bhugtan|fee|payment) (?:bhejo|bhej do|jama (?:karo|karein)|kar(?:o|ein|iye)|de do)"
)
TRANSCRIPT_PAYMENT_REQUEST = phrases(
    r"(?:unless you|you must|you (?:need|have) to) pay|"
    r"(?:पैसे|राशि) (?:ट्रांसफ़र|ट्रांसफर) (?:करें|करो)|(?:paise|paisa) transfer (?:karo|karein|kijiye)"
)
JOB = phrases(r"jobs?|internships?|offer letter|recruit(?:er|ment)|joining|नौकरी|इंटर्नशिप|भर्ती|जॉइनिंग|naukri|nokri|bharti")
FEE = phrases(r"fees?|charges?|deposit|registration payment|फीस|फ़ीस|शुल्क|जमा राशि")
HIRING_FEE_CONTEXT = phrases(r"(?:registration|joining|training|processing|application) fees?|security deposit|रजिस्ट्रेशन फीस|पंजीकरण शुल्क")
NEGATED = phrases(
    r"do not|don’t|don't|never|no need|"
    r"no (?:\w+ ){0,2}(?:fees?|charges?|deposit|payment)|"
    r"not required|without|मत|नहीं|न|बिना|mat|nahi|nahin"
)
SENDER_SUBJECT = re.compile(
    rf"(?<![{WORD}])(?:we|i|the (?:app|bank|service))(?: (?:will|can|may|must)|['’]ll)? $"
)
ROMAN_HINDI = phrases(
    r"turant|jaldi|abhi|aapka|aapko|apna|karo|karein|kijiye|bhejo|bhejiye|bhejna|batao|bataiye|bataye|paise|paisa|"
    r"bhugtan|naukri|nokri|bharti|jama|nahin|nahi|raha|rahi|rahe|hoon|batana"
)
HINDI = phrases(r"है|हैं|हूँ|का|की|के|से|मैं|हम|आपका|आपको|अपना|यह|कल|आज|कृपया|नमस्ते|देखें|भेजें|करें|भुगतान|ओटीपी")
ENGLISH = phrases(
    r"you|your|please|the|this|is|was|will|now|today|tomorrow|hello|meeting|meet|sent|received|"
    r"account|payment|send|share|fee|job|password|urgent|immediately|visit|reply|email|check|link|call|tell|from"
)
LATIN_WORD = phrases(r"[a-z]+")


def normalize_prose(value: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFKC", value).casefold()
        if unicodedata.category(char) != "Cf"
    )


def estimate_language(prose: str) -> MessageLanguage:
    latin = LATIN_WORD.search(prose) is not None
    devanagari = any(unicodedata.name(char, "").startswith("DEVANAGARI LETTER ") for char in prose)
    if devanagari and latin:
        return MessageLanguage(primary="mixed", code_mixed=True)
    if devanagari and HINDI.search(prose):
        return MessageLanguage(primary="hi", code_mixed=False)
    if ROMAN_HINDI.search(prose):
        return MessageLanguage(primary="hinglish", code_mixed=ENGLISH.search(prose) is not None)
    if ENGLISH.search(prose):
        return MessageLanguage(primary="en", code_mixed=False)
    return MessageLanguage(primary="unknown", code_mixed=False)


def hiring_fee_clauses(clauses: list[str]) -> list[str]:
    matches = []
    for index, clause in enumerate(clauses):
        if not FEE.search(clause):
            continue
        nearby = " ".join(clauses[max(0, index - 1):index + 2])
        if JOB.search(clause) or (len(nearby) <= 180 and HIRING_FEE_CONTEXT.search(clause) and JOB.search(nearby)):
            matches.append(clause)
    return matches


def prose_clauses(prose: str) -> list[str]:
    return [" ".join(part.split()) for part in re.split(r"[.!?;।॥\r\n]+", prose) if part.strip()]


# Coordinated actions can share one negation across "and"/"or"/"aur"/"और"/"या",
# while commas (without a coordinator) and contrastive words start a new directive.
CLAUSE_BOUNDARY = re.compile(
    r"(?P<soft>(?:,\s*|\s+)(?:and|or|aur|ya|और|या)\s+)"
    r"|(?P<hard>,\s+|\s+(?:but|so|then|instead|lekin|phir|लेकिन|फिर)\s+)"
)
DIRECTIVE_PATTERNS = (CREDENTIAL_REQUEST, PAYMENT_REQUEST, TRANSCRIPT_PAYMENT_REQUEST)


def active_matches(
    pattern: re.Pattern[str], clause: str, *, directives: tuple[re.Pattern[str], ...] = DIRECTIVE_PATTERNS,
) -> list[re.Match[str]]:
    """Return matches of ``pattern`` not governed by a negation.

    A negation governs its own segment and carries across a coordinating
    conjunction when the previous segment prohibits another matched directive.
    A plain comma or contrastive word resets the negation so an independent
    positive directive still counts.
    """
    segments: list[tuple[int, int, bool]] = []
    start, soft_before, carry = 0, False, False
    boundaries = [*CLAUSE_BOUNDARY.finditer(clause), None]
    for boundary in boundaries:
        end = boundary.start() if boundary else len(clause)
        text = clause[start:end]
        directly = NEGATED.search(text) is not None
        negated = directly or (soft_before and carry)
        carry = negated and any(item.search(text) for item in directives)
        segments.append((start, end, negated))
        if boundary:
            soft_before = boundary.lastgroup == "soft"
            start = boundary.end()

    active: list[re.Match[str]] = []
    index = 0
    for match in pattern.finditer(clause):
        while index < len(segments) and match.start() >= segments[index][1]:
            index += 1
        if index < len(segments) and not segments[index][2]:
            active.append(match)
    return active


def requests_match(
    pattern: re.Pattern[str], clause: str, *, directives: tuple[re.Pattern[str], ...] = DIRECTIVE_PATTERNS,
) -> bool:
    return bool(active_matches(pattern, clause, directives=directives))


def message_indicators(
    prose: str, *, transcript: bool = False, directives: tuple[re.Pattern[str], ...] = DIRECTIVE_PATTERNS,
) -> list[Indicator]:
    clauses = prose_clauses(prose)
    credentials_requested = any(
        not SENDER_SUBJECT.search(clause, 0, match.start())
        for clause in clauses
        for match in active_matches(CREDENTIAL_REQUEST, clause, directives=directives)
    )
    payment_requested = any(
        requests_match(PAYMENT_REQUEST, clause, directives=directives)
        or (transcript and requests_match(TRANSCRIPT_PAYMENT_REQUEST, clause, directives=directives))
        for clause in clauses
    )
    hiring_fees = hiring_fee_clauses(clauses)
    hiring_fee_requested = any(requests_match(PAYMENT_REQUEST, clause, directives=directives) for clause in hiring_fees)
    normalized = " ".join(prose.split())
    indicators: list[Indicator] = []
    subject = text("The transcript", "लिखित बातचीत") if transcript else text("The message", "मैसेज")

    if URGENT.search(normalized):
        indicators.append(signal("urgency", text("Urgent wording", "जल्दबाज़ी वाले शब्द"), text(
            f"{subject.en} uses wording that may pressure you to act quickly.",
            f"{subject.hi} में ऐसे शब्द हैं जो जल्दी कार्रवाई करने का दबाव बना सकते हैं।",
        )))
    if ACCOUNT_THREAT.search(normalized):
        indicators.append(signal("account_threat", text("Account or service pressure", "खाता या सेवा बंद होने का दबाव"), text(
            f"{subject.en} refers to an account or service being blocked, locked, or suspended.",
            f"{subject.hi} में किसी खाते या सेवा को बंद, ब्लॉक या निलंबित करने की बात है।",
        )))
    if credentials_requested:
        indicators.append(signal("credential_request", text("Request for a code or password", "कोड या पासवर्ड की माँग"), text(
            "The wording appears to ask you to share a code, password, or sign-in details.",
            f"{subject.hi} के शब्दों से लगता है कि आपसे कोड, पासवर्ड या साइन-इन की जानकारी साझा करने को कहा गया है।",
        ), severity="medium"))
    elif CREDENTIAL_MENTION.search(normalized):
        indicators.append(signal("credential_request", text("Code or sign-in details mentioned", "कोड या साइन-इन की जानकारी का ज़िक्र"), text(
            f"{subject.en} mentions a code or sign-in details. Legitimate security notices can mention these too.",
            f"{subject.hi} में कोड या साइन-इन की जानकारी का ज़िक्र है। असली सुरक्षा सूचनाओं में भी इनका ज़िक्र हो सकता है।",
        )))
    if hiring_fees:
        detail = text(
            "The wording appears to require a fee or deposit for a job or internship.",
            f"{subject.hi} से लगता है कि नौकरी या इंटर्नशिप के लिए फीस या जमा राशि माँगी गई है।",
        ) if hiring_fee_requested else text(
            "The wording mentions a fee or deposit in the context of a job or internship.",
            f"{subject.hi} में नौकरी या इंटर्नशिप के संदर्भ में फीस या जमा राशि का ज़िक्र है।",
        )
        indicators.append(signal(
            "recruitment_fee", text("Hiring-related fee", "भर्ती से जुड़ी फीस"), detail,
            severity="medium" if hiring_fee_requested else "low",
        ))
    elif payment_requested:
        indicators.append(signal("payment_request", text("Payment or transfer request", "भुगतान या पैसे भेजने का अनुरोध"), text(
            "The wording appears to ask you to pay or transfer money.",
            f"{subject.hi} के शब्दों से लगता है कि आपसे भुगतान करने या पैसे भेजने को कहा गया है।",
        ), severity="medium"))
    elif PAYMENT_MENTION.search(normalized):
        indicators.append(signal("payment_request", text("Payment mentioned", "भुगतान का ज़िक्र"), text(
            f"{subject.en} mentions a payment, fee, or transfer. This alone is common in legitimate messages.",
            f"{subject.hi} में भुगतान, फीस या पैसे भेजने का ज़िक्र है। असली मैसेज में भी ऐसे शब्द आम हैं।",
        )))
    return indicators
