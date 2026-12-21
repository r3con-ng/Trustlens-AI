from datetime import UTC, datetime
from uuid import uuid4

from ..api.schemas import CallTranscriptReport, Check, Indicator
from ..intelligence.urlhaus import UrlhausFeed
from .embedded_urls import (
    embedded_link_check,
    embedded_reputation,
    inspect_embedded_links,
)
from .evidence import signal, text
from .message_engine import warrants_review
from .message_patterns import (
    DIRECTIVE_PATTERNS,
    estimate_language,
    message_indicators,
    normalize_prose,
    phrases,
    prose_clauses,
    requests_match,
)

AUTHORITY_CLAIM = phrases(
    r"(?<!not )(?:calling|speaking|i am|i['’]m|we are|we['’]re) from "
    r"(?:a |the |your )?(?:police|bank|cbi|cyber cell|customs|income tax department)|"
    r"(?:this call is|the call is|this is) from "
    r"(?:a |the |your )?(?:police|bank|cbi|cyber cell|customs|income tax department)|"
    r"(?:i am|i['’]m|this is) (?:a |an |the )?(?:police officer|bank officer|customs officer|police|cbi|"
    r"cyber cell|income tax department|income tax officer)|"
    r"(?:मैं|हम) (?:पुलिस|बैंक|सीबीआई|साइबर सेल|कस्टम विभाग) से (?:बोल|बात कर|कॉल कर)|"
    r"(?:मैं|हम) (?:पुलिस|बैंक|कस्टम) अधिकारी (?:हूँ|हैं)|"
    r"(?:main |hum )?(?:police|bank|cbi|cyber cell|customs) se (?:bol|baat kar|call kar) rah(?:a|i|e)"
)
ARREST_THREAT = phrases(
    r"you (?:will be|are being|may be|could be) (?:arrested|taken into custody)|"
    r"you(?: are|['’]re) (?:now )?under (?:digital )?arrest|we (?:will|can) arrest you|"
    r"(?:there is|we have) a warrant for your arrest|"
    r"आपको (?:गिरफ़्तार|गिरफ्तार) किया जाएगा|आपको हिरासत में लिया जाएगा|आप डिजिटल अरेस्ट (?:में|के तहत) हैं|"
    r"आपके खिलाफ (?:वारंट|गिरफ़्तारी वारंट) है|"
    r"aapko (?:giraftar|girftar|arrest) kiya ja(?:ega|yega)|aapko digital arrest kiya ja(?:ega|yega)|"
    r"aap digital arrest me(?:in)? hain|aapke khilaaf (?:warrant|giraftari warrant) hai"
)
SECRECY_PRESSURE = phrases(
    r"(?:do not|don['’]t|never) tell (?:anyone|your family)(?: about (?:this call|the call|the case|this$)|$)|"
    r"(?:do not|don['’]t) (?:call|contact) (?:your |the )?(?:bank|police)|"
    r"keep (?:this(?: call)?|the call) (?:secret|to yourself)|"
    r"किसी को (?:इस कॉल के बारे में )?(?:मत बता(?:ना|इए|एँ|एं)|न बता(?:एँ|एं|इए))|"
    r"kisi ko (?:is call ke baare mein )?(?:mat batana|mat batao)"
)
REMOTE_ACCESS = phrases(
    r"share your screen|(?:start|enable|turn on) screen[ -]sharing|"
    r"(?:give us|allow|enable) remote access|(?:install|download) (?:a |the )?remote[ -]access (?:app|tool)|"
    r"(?:install|download|open) (?:anydesk|teamviewer|rustdesk|ultraviewer|quicksupport|airdroid|screenconnect)|"
    r"(?:anydesk|teamviewer|rustdesk|ultraviewer|quicksupport|airdroid|screenconnect) (?:install|download) kar(?:o|e|iye)|"
    r"स्क्रीन (?:शेयर|साझा) (?:करें|कीजिए|करो)|रिमोट एक्सेस (?:दें|दीजिए)|"
    r"screen share (?:karo|karein|kijiye)|remote access (?:do|de do|dijiye)"
)
SAFE_ACCOUNT_TRANSFER = phrases(
    r"(?:transfer|move|send) (?:all )?(?:your |the )?(?:(?:money|funds|savings|balance) )?"
    r"(?:into|to) (?:a |the |this )?(?:safe|secure|protected) account|"
    r"सुरक्षित खाते में (?:पैसे |राशि )?(?:भेजें|भेजो|जमा करें|ट्रांसफ़र करें|ट्रांसफर करें)|"
    r"safe account me(?:in)? (?:paise |paisa )?(?:transfer karo|bhejo|bhej do)"
)
CALL_DIRECTIVES = (*DIRECTIVE_PATTERNS, REMOTE_ACCESS, SAFE_ACCOUNT_TRANSFER)


def call_indicators(prose: str) -> list[Indicator]:
    clauses = prose_clauses(prose)
    indicators = []

    if any(AUTHORITY_CLAIM.search(clause) for clause in clauses):
        indicators.append(signal("authority_claim", text("Claim of authority", "अधिकारी या संस्था से होने का दावा"), text(
            "Someone in the transcript appears to speak on behalf of an authority. The claim is unverified.",
            "लिखित बातचीत में कोई किसी अधिकारी या संस्था की ओर से बोलने का दावा करता दिखता है। इस दावे की पुष्टि नहीं हुई है।",
        )))
    if any(ARREST_THREAT.search(clause) for clause in clauses):
        indicators.append(signal("arrest_threat", text("Threat of arrest or custody", "गिरफ़्तारी या हिरासत की धमकी"), text(
            "The wording refers to the listener being arrested or taken into custody.",
            "बातचीत में सुनने वाले को गिरफ़्तार करने या हिरासत में लेने की बात कही गई है।",
        )))
    if any(SECRECY_PRESSURE.search(clause) for clause in clauses):
        indicators.append(signal("secrecy_pressure", text("Pressure to keep the call secret", "कॉल की बात छिपाने का दबाव"), text(
            "The wording appears to discourage telling someone about the call or checking with the organisation independently.",
            "बातचीत में किसी को कॉल के बारे में बताने या संस्था से खुद पुष्टि करने से रोका जाता दिखता है।",
        )))
    if any(requests_match(REMOTE_ACCESS, clause, directives=CALL_DIRECTIVES) for clause in clauses):
        indicators.append(signal("remote_access_request", text("Screen-sharing or remote access request", "स्क्रीन शेयर करने या रिमोट एक्सेस की माँग"), text(
            "The wording appears to ask someone to show their screen, give remote access, or install a remote access tool.",
            "बातचीत में स्क्रीन दिखाने, रिमोट एक्सेस देने या उसका ऐप इंस्टॉल करने को कहा जाता दिखता है।",
        ), severity="medium"))
    if any(requests_match(SAFE_ACCOUNT_TRANSFER, clause, directives=CALL_DIRECTIVES) for clause in clauses):
        indicators.append(signal("safe_account_transfer", text("Transfer to a purported safe account", "कथित सुरक्षित खाते में पैसे भेजने की माँग"), text(
            "The wording appears to ask someone to move money to an account described as safe or secure.",
            "बातचीत में पैसे ऐसे खाते में भेजने को कहा जाता दिखता है जिसे सुरक्षित बताया गया है।",
        ), severity="medium"))
    return indicators


def analyze_call_transcript(transcript: str, feed: UrlhausFeed | None = None) -> CallTranscriptReport:
    links = inspect_embedded_links(transcript, feed)
    intelligence, reputation = embedded_reputation(links, feed)
    prose = normalize_prose(links.prose)
    indicators = message_indicators(prose, transcript=True, directives=CALL_DIRECTIVES) + call_indicators(prose)
    names = {indicator.name for indicator in indicators}
    requests = {indicator.name for indicator in indicators if indicator.severity == "medium"}
    call_pressure = bool(names & {"arrest_threat", "secrecy_pressure"})
    remote_pressure = call_pressure or bool(names & {"urgency", "account_threat"})
    suspicious = (
        warrants_review(indicators, links.checked)
        or "safe_account_transfer" in requests
        or ("arrest_threat" in names and bool(names & {"authority_claim", "secrecy_pressure"}))
        or ("payment_request" in requests and call_pressure)
        or ("remote_access_request" in requests and remote_pressure)
    )
    if suspicious:
        summary = text(
            "Wording in the transcript or a web address deserves a closer look. Verify independently before acting on the call.",
            "लिखित बातचीत की किसी बात या वेब पते की दोबारा जाँच करें। कॉल पर कही गई बात मानने से पहले खुद पुष्टि करें।",
        )
    elif indicators or any(link.indicators for link in links.checked):
        summary = text(
            "Some signals need more context. The transcript does not establish whether the request was legitimate.",
            "कुछ संकेतों को समझने के लिए और संदर्भ चाहिए। लिखित बातचीत से अनुरोध के असली होने की पुष्टि नहीं होती।",
        )
    else:
        summary = text(
            "The completed checks found no common warning signs. The call may still be unsafe.",
            "पूरी हुई जाँचों में कोई आम चेतावनी संकेत नहीं मिला। फिर भी कॉल असुरक्षित हो सकती है।",
        )

    recommendations = [
        text(
            "Verify the request by contacting the organisation through its official number or app.",
            "संस्था के आधिकारिक नंबर या ऐप से संपर्क कर अनुरोध की पुष्टि करें।",
        ),
        text(
            "Keep one-time codes, PINs, and passwords private during calls.",
            "कॉल पर OTP, PIN और पासवर्ड साझा न करें।",
        ),
    ]
    if requests & {"payment_request", "safe_account_transfer", "recruitment_fee"}:
        recommendations.append(text(
            "Pause any transfer and verify payment details independently before sending money.",
            "पैसे भेजने से पहले रुकें और किसी भरोसेमंद ज़रिए से भुगतान की जानकारी की पुष्टि करें।",
        ))
    if "remote_access_request" in requests:
        recommendations.append(text(
            "Confirm the support channel independently before sharing your screen or allowing remote access.",
            "स्क्रीन शेयर करने या रिमोट एक्सेस देने से पहले सहायता सेवा की खुद पुष्टि करें।",
        ))

    return CallTranscriptReport(
        scan_id=uuid4().hex,
        created_at=datetime.now(UTC),
        assessment="suspicious" if suspicious else "inconclusive",
        language=estimate_language(prose),
        summary=summary,
        indicators=indicators,
        intelligence=intelligence,
        threat_categories=["malware_distribution"] if intelligence.status == "match" else [],
        embedded_urls=links.checked,
        checks=[
            Check(
                name="call_transcript_patterns",
                title=text("Transcript wording", "लिखित बातचीत के शब्द"),
                status="completed",
                detail=text(
                    "Checked the written words for threats, claims of authority, secrecy, and requests for codes, money, or remote access.",
                    "धमकी, किसी संस्था से होने का दावा, बात छिपाने का दबाव और कोड, पैसे या रिमोट एक्सेस की माँग के संकेत जाँचे गए।",
                ),
            ),
            embedded_link_check(links, transcript=True),
            reputation,
            Check(
                name="model_inference", title=text("Trained model", "प्रशिक्षित मॉडल"), status="not_available",
                detail=text("No trained transcript model was used.", "किसी प्रशिक्षित कॉल मॉडल का इस्तेमाल नहीं किया गया।"),
            ),
        ],
        recommendations=recommendations,
        limitations=[
            text(
                "Signals can come from anyone's words in the transcript. The check cannot establish who said them or verify the caller's identity.",
                "संकेत बातचीत में किसी के भी शब्दों से आ सकते हैं। जाँच यह तय नहीं कर सकती कि किसने क्या कहा, न ही कॉल करने वाले की पहचान की पुष्टि करती है।",
            ),
            text(
                "The check estimates language from the written text and can miss scams or flag legitimate calls. It does not analyse audio or verify whether a voice is genuine.",
                "भाषा का अनुमान लिखित टेक्स्ट से लगाया जाता है। जाँच कुछ ठगी छोड़ सकती है या असली कॉल पर भी संकेत दिखा सकती है। यह ऑडियो नहीं जाँचती और आवाज़ असली है या नहीं, इसकी पुष्टि नहीं करती।",
            ),
        ],
    )
