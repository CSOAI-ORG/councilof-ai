"""GDPR (Regulation (EU) 2016/679, CELEX 32016R0679) public-trace predicates.

gdpr-13  Art 13(1)(a): identity and contact details of the controller, in a published
         privacy notice.
gdpr-14  Art 14(1)(a) + 14(2)(f): the same, plus a statement of the source(s) of personal
         data not obtained from the data subject.
gdpr-37  Art 37(7) (and 13(1)(b)/14(1)(b)): published contact details of the data
         protection officer.

v0.2.0 (development data: held-out-v1 audit notes only):
  * controller-term hits in DPF / onward-transfer / agent-liability sentences, or where the sentence
    names another party (customer, enterprise, third party ...) as controller, no longer count;
  * alternative identification: a legal entity defined as "we"/"us"/"our" in the notice plus a postal
    address (near the definition, or anywhere after the entity's own name);
  * PDF notices are read through pdftotext (discovery.doc_from);
  * gdpr-14 source statements must be a first-person (or defined-alias) statement, or a passive/heading
    statement, that is not conditional, not negated, not in a rights/Art-14 information-items list.
"""
from __future__ import annotations

import re

from . import core, discovery
from .base import Predicate, decide
from .core import compile_class, find_contacts, in_window, is_self_link, rank_contacts, snippet

# v0.3 evidence pointers: contacts whose value names the role are preferred over the nearest one.
PRIVACY_ROLE = re.compile(r"privacy|datenschutz|data-?protection|dataprotection|gdpr|rgpd|dsgvo|dpo|donnees|dati|datos|legal", re.I)
DPO_ROLE = re.compile(r"dpo|dsb|privacy|datenschutz|data-?protection|dataprotection|gdpr|rgpd|protection", re.I)

CONTROLLER = compile_class(
    "data controller|controller|joint controller|verantwortliche*|verantwortliche stelle|verantwortlich|"
    "responsable du traitement|responsable de traitement|responsables du traitement|"
    "titolare del trattamento|titolari del trattamento|responsable del tratamiento|"
    "verwerkingsverantwoordelijke|administrator danych|administratorem danych|správce osobních údajů|"
    "rekisterinpitäjä|personuppgiftsansvarig|dataansvarlig|behandlingsansvarlig"
)
CONTROLLER_PHRASE = re.compile(
    r"(?<![\w])responsible\s+for\s+(?:the\s+)?(?:data\s+)?(?:processing|collection)(?![\w])|"
    r"(?<![\w])(?:which|what)\s+(?:entity|company|body)\s+is\s+responsible(?![\w])|"
    r"(?<![\w])responsible\s+for\s+(?:your\s+)?personal\s+(?:data|information)(?![\w])", re.I)
# Legal-entity form near the controller mention = the controller's identity (case-sensitive).
LEGAL_ENTITY = re.compile(
    r"(?<![\w])(?:GmbH|AG|SE|KGaA|KG|e\.\s?V\.|S\.A\.|SAS|SA|GIE|S\.A\.S\.|SARL|S\.à\s?r\.l\.|S\.p\.A\.|SpA|S\.r\.l\.|Srl|"
    r"S\.L\.|B\.V\.|BV|N\.V\.|NV|Ltd\.?|Limited|PLC|plc|Inc\.?|LLC|L\.L\.C\.|Corp\.?|Corporation|Oy|Oyj|AB|A/S|ASA|ApS|"
    r"Sp\.\s?z\s?o\.o\.|s\.r\.o\.|a\.s\.|Foundation|Stiftung|Fondation|Fundación|Fondazione|Association|Verein|"
    r"Trust|Group|Holding|Aktiengesellschaft|Kommanditgesellschaft|Gesellschaft\s+mit\s+beschränkter\s+Haftung|"
    r"Société\s+Anonyme|Société\s+par\s+actions\s+simplifiée)(?![\w])")
SOURCE_NOUN = re.compile("|".join([
    r"(?<![\w])sources?\s+of\s+(?:the\s+|your\s+|such\s+)?(?:personal\s+)?(?:data|information)(?![\w])",
    r"(?<![\w])(?:herkunft|quelle)n?\s+(?:der\s+)?(?:personenbezogenen\s+)?daten(?![\w])",
    r"(?<![\w])sources?\s+des\s+données(?![\w])", r"(?<![\w])fonte\s+dei\s+dati(?![\w])",
    r"(?<![\w])origen\s+de\s+(?:los\s+)?datos(?![\w])",
    r"(?<![\w])bron(?:nen)?\s+van\s+(?:de\s+)?(?:persoons)?gegevens(?![\w])"]), re.I)
SOURCE_TYPE = re.compile(
    r"(?<![\w])(?:third[-\s]part(?:y|ies)|publicly\s+available|public\s+(?:sources|registers?|databases?)|databases?|"
    r"registers?|credit\s+(?:agencies|reference\s+agencies|bureaus?)|data\s+brokers?|partners|agencies|social\s+(?:networks|media)|"
    r"dritten|dritte|auskunfteien|öffentlich|registern?|tiers|terzi|terceros|derden|registres?|registri|registros?)(?![\w])", re.I)


DPO = compile_class(
    "data protection officer|data privacy officer|dpo|datenschutzbeauftragte*|délégué à la protection des données|"
    "déléguée à la protection des données|responsabile della protezione dei dati|delegado de protección de datos|"
    "functionaris voor gegevensbescherming|inspektor ochrony danych|pověřenec pro ochranu osobních údajů|"
    "tietosuojavastaava|dataskyddsombud|databeskyttelsesrådgiver|personvernombud"
)
DPO_LINK = compile_class(
    "data protection officer|dpo|datenschutzbeauftragte*|délégué à la protection des données|"
    "responsabile della protezione dei dati|delegado de protección de datos|functionaris voor gegevensbescherming")
NEGATION_BEFORE = re.compile(
    r"(?<![\w])(?:not|no|nor|without|kein\w*|nicht|pas|non|niet|geen|ningún|nessun\w*)(?![\w])[^.!?]{0,60}$", re.I)
CONTACT_LINK_TOKENS = ("contact", "kontakt", "form", "formular", "formulaire", "modulo", "formulario",
                       "contacto", "contatt", "dpo", "privacy", "dataprotection", "datenschutz", "request")
CONTACT_ANCHOR = compile_class("contact*|kontakt*|form|formular*|formulaire|modulo|formulario|contatt*|write to us|e-mail|email|here|hier|ici|qui|aquí")



# ----------------------------------------------------------------------------- controller identification
TRANSFER_CTX = re.compile(r"onward\s+transfers?|data\s+privacy\s+framework|(?<![\w])DPF(?![\w])|privacy\s+shield|"
                          r"(?<![\w])agents?(?![\w])|(?<![\w])liab(?:le|ility)(?![\w])", re.I)
OTHER_PARTY = re.compile(r"(?<![\w])(?:third[-\s]part(?:y|ies)|customers?|enterprises?|clients?|merchants?|employers?|"
                         r"vendors?|advertisers?|(?:group|namespace|account)\s+owners?|social\s+networks?|"
                         r"platform\s+providers?|(?:independent\s+)?partners?)(?![\w])", re.I)

ANOTHER_BEFORE = re.compile(r"(?<![\w])(?:another|other|a\s+different|any)\s+(?:data\s+)?$", re.I)


def controller_hits(text, doc=None):
    """Controller-term offsets. v0.2: with `doc`, drops hits whose sentence is a DPF/onward-transfer/
    agent-liability clause, or names another party before the term in the same sentence."""
    hits = [m.start() for m in CONTROLLER.finditer(text)]
    hits += [m.start() for m in CONTROLLER_PHRASE.finditer(text)]
    hits = sorted(set(hits))
    if doc is None:
        return hits
    keep = []
    for at in hits:
        s, e = core.sentence_bounds(doc, at)
        sent = text[s:e]
        if TRANSFER_CTX.search(sent):
            continue
        if OTHER_PARTY.search(text, s, at):
            continue
        if ANOTHER_BEFORE.search(text[max(0, at - 40):at]):
            continue  # "transfer that data to another data controller" (portability right), "other controllers"
        keep.append(at)
    return keep


def controller_term_contact(doc):
    """v0.1 rule on the filtered hits: controller mention with a legal-entity form within [-300,+400]
    chars and an email or postal address within [-600,+1500] chars."""
    contacts = [h for h in find_contacts(doc.text) if h[1] in ("email", "postal")]
    for at in controller_hits(doc.text, doc):
        ent = [m for m in LEGAL_ENTITY.finditer(doc.text, max(0, at - 300), at + 400)]
        if not ent:
            continue
        near = rank_contacts(in_window(contacts, at, 600, 1500), at, PRIVACY_ROLE)
        if near:
            return {"identified_by": "controller_term", "controller_at": at, "entity": ent[0].group(0),
                    "contact": near[0][1:3], "contact_offset": near[0][0], "pointer_basis": near[0][3],
                    "snippet": snippet(doc.text, at),
                    "contact_snippet": snippet(doc.text, near[0][0], 80), "aliases": []}
    return None


# A definition that makes the notice's author "we/us/our":  ("ABI", "we", "our" or "us") /
# (sometimes referred to by "we" or "our" below) / (hereinafter referred to as "Adyen" or "we") / („wir“)
_Q_OPEN, _Q_CLOSE = "[“\"‘'«„‚]", "[”\"’'»“‘]"
_WE = r"(?:we|us|our|wir|uns|nous|noi|nosotros|wij|ons)"
SELF_DEF = re.compile(
    r"\([^()]{0,120}?" + _Q_OPEN + r"\s*" + _WE + r"\s*" + _Q_CLOSE + r"[^()]{0,80}?\)"
    r"|(?<![\w])(?:hereinafter|hereafter|henceforth|nachfolgend|im\s+folgenden|ci-après|di\s+seguito|en\s+adelante|hierna)"
    r"[^.()]{0,60}?" + _Q_OPEN + r"\s*" + _WE + r"\s*" + _Q_CLOSE, re.I)
_ALIAS = re.compile(_Q_OPEN + r"\s*([A-Z][\w&.\-]{1,30}(?:\s[A-Z][\w&.\-]{1,30}){0,2})\s*" + _Q_CLOSE)
_NAME_STOP = {"The", "This", "These", "Our", "Der", "Die", "Das", "La", "Le", "Les", "El", "Il", "De", "Het", "Een", "A", "An"}
SELF_DEF_ENTITY_BEFORE = 400       # the defined legal entity must end within 400 chars before the definition
SELF_DEF_CONTACT = (600, 1500)     # postal address window around the definition
NAME_BEFORE_ADDRESS = 120          # ... or the entity's own name within 120 chars before an address


def entity_name_key(text, ent):
    """First token of the capitalised run that ends at a legal-entity form ('GitLab' for 'GitLab B.V.',
    'ANHEUSER-BUSCH' for 'ANHEUSER-BUSCH INBEV SA/NV', 'OpenJS' for 'the OpenJS Foundation')."""
    toks = text[max(0, ent.start() - 80):ent.start()].split()
    run = []
    for tok in reversed(toks):
        w = tok.strip(",;:/()[]\"“”'’")
        if w and (w[0].isupper() or w[0].isdigit()) and w not in _NAME_STOP:
            run.append(w)
        else:
            break
    run = [w for w in reversed(run) if not LEGAL_ENTITY.fullmatch(w) and len(re.sub(r"[^\w]", "", w)) >= 3]
    return run[0] if run else None


def controller_self_identification(doc):
    """v0.2 alternative controller identification: a legal entity defined as we/us/our in the notice
    and a postal address either within [-600,+1500] of the definition or anywhere in the notice with the
    entity's own name within 120 chars before it. Email alone is not enough on this path."""
    text = doc.text
    postal = [h for h in find_contacts(text) if h[1] == "postal"]
    for m in SELF_DEF.finditer(text):
        ents = list(LEGAL_ENTITY.finditer(text, max(0, m.start() - SELF_DEF_ENTITY_BEFORE), m.start() + 1))
        if not ents:
            continue
        ent = ents[-1]
        key = entity_name_key(text, ent)
        if not key:
            continue
        near = in_window(postal, m.start(), *SELF_DEF_CONTACT)
        how = "near definition"
        if not near:
            near = [h for h in postal if key.lower() in text[max(0, h[0] - NAME_BEFORE_ADDRESS):h[0]].lower()]
            how = "after entity name"
        if near:
            aliases = [a for a in _ALIAS.findall(m.group(0)) if a.lower() not in ("we", "us", "our")]
            return {"identified_by": "self_identification", "controller_at": m.start(), "entity": ent.group(0),
                    "entity_name": key, "contact": near[0][1:], "contact_how": how,
                    "snippet": snippet(text, m.start()), "contact_snippet": snippet(text, near[0][0], 80),
                    "aliases": aliases}
    return None


def controller_identity_contact(doc):
    return controller_term_contact(doc) or controller_self_identification(doc)


# ----------------------------------------------------------------------------- source statement (gdpr-14)
_SRC = (r"(?:other\s+|external\s+|selected\s+|trusted\s+)?(?:third[-\s]part(?:y|ies)|companies|parties|organi[sz]ations|"
        r"partners|business\s+partners|vendors|resellers|affiliates|data\s+brokers|social\s+(?:networks|media)|"
        r"publicly\s+(?:available|accessible)\s+sources|public\s+(?:sources|registers?|databases?)|"
        r"credit\s+(?:agencies|reference\s+agencies|bureaus?)|service\s+providers|other\s+sources)(?![\w])")
_VERB = r"(?:obtain|obtains|obtained|receive|receives|received|collect|collects|collected|get|gets|gather|gathers|source|sources)"
_W = r"[\w'’\-]+\s+"


def _source_patterns(aliases=(), alias_only=False):
    subj = r"(?:" + "|".join(re.escape(a) for a in aliases) + ")" if aliases else r"(?:we)"
    pats = [
        # we (may also) collect ... data ... from third parties
        re.compile(r"(?<![\w])" + subj + r"\s+(?:" + _W + r"){0,3}?" + _VERB + r"\s+(?:" + _W + r"){0,8}?(?:data|information)\s+"
                   r"(?:" + _W + r"){0,6}?from\s+" + _SRC, re.I),
        # data / information (that) we receive from third parties
        re.compile(r"(?<![\w])(?:data|information)\s+(?:that\s+|which\s+)?" + subj + r"\s+(?:" + _W + r"){0,2}?" + _VERB +
                   r"\s+(?:" + _W + r"){0,4}?from\s+" + _SRC, re.I),
        # third parties ... provide us with / share with us ... data
        re.compile(_SRC + r"\s+(?:" + _W + r"){0,4}?(?:provide|provides|share|shares|disclose|discloses|transfer|transfers)\s+"
                   r"(?:" + _W + r"){0,3}?(?:to\s+us|with\s+us|us\s+with)", re.I),
        # passive: data is obtained ... from/through ... third parties / databases / registers
        re.compile(r"(?<![\w])(?:data|information)\s+(?:about\s+you\s+)?(?:is|are|was|were|may\s+be|might\s+be|can\s+be|is\s+also|are\s+also)\s+"
                   r"(?:also\s+)?(?:obtained|collected|received|sourced)\s+(?:" + _W + r"){0,6}?(?:from|through|via)\s+(?:" + _W + r"){0,3}?"
                   r"(?:third[-\s]part(?:y|ies)|sources|databases|registers|partners|companies|organi[sz]ations|credit\s+(?:agencies|reference))(?![\w])", re.I),
        re.compile(r"(?<![\w])(?:wir|uns)(?![\w])[^.]{0,100}?(?<![\w])daten(?![\w])[^.]{0,80}?(?<![\w])(?:von|bei)\s+dritten(?![\w])", re.I),
        re.compile(r"(?<![\w])nous(?![\w])[^.]{0,100}?données[^.]{0,80}?(?:auprès\s+de|de\s+la\s+part\s+de)\s+tiers(?![\w])", re.I),
        re.compile(r"(?<![\w])(?:riceviamo|raccogliamo|otteniamo|acquisiamo)(?![\w])[^.]{0,80}?dati[^.]{0,80}?(?:presso|da)\s+terz[ie](?![\w])", re.I),
        re.compile(r"(?<![\w])(?:recibimos|obtenemos|recopilamos|recabamos)(?![\w])[^.]{0,80}?datos[^.]{0,80}?(?:de|a\s+través\s+de)\s+terceros(?![\w])", re.I),
        re.compile(r"(?<![\w])(?:wij|we)\s+(?:\w+\s+){0,4}?(?:ontvangen|verkrijgen|verzamelen)(?![\w])[^.]{0,80}?gegevens[^.]{0,80}?van\s+derden(?![\w])", re.I),
    ]
    return pats[:2] if alias_only else pats


SOURCE_PATTERNS = _source_patterns()
# heading/noun form: "Sources of personal data: credit agencies ..." (a colon or include/are directly after)
SOURCE_HEADING_LEAD = re.compile(r"\s*(?::|–|—|-\s|(?:include|includes|are|is|comprise|may\s+include)(?![\w]))", re.I)
CONDITIONAL_BEFORE = re.compile(
    r"(?<![\w])(?:when|whenever|where|if|in\s+case|insofar|to\s+the\s+extent|unless|wenn|soweit|sofern|falls|"
    r"lorsque|si|quand|quando|qualora|cuando|wanneer|indien)(?![\w])", re.I)
NEGATION_NEAR = re.compile(r"(?<![\w])(?:not|never|no|nor|nicht|keine?|pas|jamais|non|niet|geen|nunca)(?![\w])", re.I)
RIGHTS_OR_TEMPLATE = re.compile(
    r"right\s+to|you\s+have\s+the\s+right|entitled\s+to|the\s+source\s+from\s+which|information\s+(?:about|on|regarding|as\s+to)\s+"
    r"(?:the\s+)?(?:source|origin)|recht\s+auf|droit\s+(?:d['’]|de)|diritto\s+di|derecho\s+a", re.I)
# Art 13/14 information items: two or more within 400 chars before = an enumeration of what is owed
ART14_ITEMS = re.compile(
    r"the\s+purposes?\s+of\s+the\s+processing|legal\s+basis|the\s+recipients\s+or\s+categories\s+of\s+recipients|"
    r"identity\s+and\s+(?:the\s+)?contact\s+details|the\s+period\s+(?:for|during)\s+which|existence\s+of\s+automated|"
    r"categories\s+of\s+personal\s+data\s+concerned|right\s+to\s+lodge\s+a\s+complaint|file\s+a\s+claim", re.I)


def _source_rejected(doc, start, end):
    """Why a candidate source statement at [start,end) is not a statement that this controller obtains
    data from other sources; None if it stands."""
    s, e = core.sentence_bounds(doc, start)
    t = doc.text
    if CONDITIONAL_BEFORE.search(t, s, start + 1) or CONDITIONAL_BEFORE.match(t, start):
        return "conditional"
    if NEGATION_NEAR.search(t, max(s, start - 50), end):
        return "negated"
    if RIGHTS_OR_TEMPLATE.search(t[s:e]):
        return "rights-or-template wording"
    if len(ART14_ITEMS.findall(t, max(0, start - 400), start)) >= 2:
        return "inside a list of Art 13/14 information items"
    return None


def source_statement(doc, aliases=()):
    """First accepted source statement (match object) and the list of rejected candidates."""
    # SOURCE_PATTERNS (subject "we") always; the notice's defined alias ("ABI", "GitLab") as an extra subject
    pats = list(SOURCE_PATTERNS) + (_source_patterns(aliases, alias_only=True) if aliases else [])
    rejected, cands = [], []
    for rx in pats:
        cands += [(m.start(), m.end(), m) for m in rx.finditer(doc.text)]
    for n in SOURCE_NOUN.finditer(doc.text):
        if SOURCE_HEADING_LEAD.match(doc.text, n.end()) and SOURCE_TYPE.search(doc.text, n.end(), n.end() + 150):
            cands.append((n.start(), n.end(), n))
    for s, e, m in sorted(cands, key=lambda c: c[0]):
        why = _source_rejected(doc, s, e)
        if why is None:
            return m, rejected
        rejected.append({"at": s, "why": why, "snippet": snippet(doc.text, s, 90)})
    return None, rejected


def inside_email(text, at):
    """True when offset `at` falls inside an email address token."""
    return any(e.start() <= at < e.end() for e in core.EMAIL.finditer(text, max(0, at - 64), at + 260))


class _GdprNoticeBase(Predicate):
    NEED_SOURCE = False

    def evaluate(self, entry_url, rec):
        entry = rec.get(entry_url, "entry")
        entry_doc = discovery.doc_from(entry)
        if entry_doc is None:
            r, why = decide(False, entry, [])
            return r, {}, [], why
        docs, selected, sig = discovery.notice_documents(entry_url, rec, entry, entry_doc)
        signals = dict(sig, notices_read=[d.url for d in docs], per_notice=[])
        evidence, found = [], False
        for d in docs:
            hit = controller_identity_contact(d)
            src, rej = (source_statement(d, hit["aliases"] if hit else ()) if self.NEED_SOURCE else (None, []))
            row = {"url": d.url, "format": d.kind, "controller_identity_contact": bool(hit),
                   "identified_by": hit["identified_by"] if hit else None}
            if self.NEED_SOURCE:
                row["source_statement"] = bool(src)
                row["source_rejected"] = rej[:5]
            signals["per_notice"].append(row)
            if hit and (src or not self.NEED_SOURCE):
                found = True
                ev = {"url": d.url, "kind": "controller", "identified_by": hit["identified_by"], "entity_form": hit["entity"],
                      "snippet": hit["snippet"], "contact_kind": hit["contact"][0], "contact_snippet": hit["contact_snippet"]}
                if hit.get("entity_name"):
                    ev["entity_name"] = hit["entity_name"]
                evidence.append(ev)
                if src:
                    evidence.append({"url": d.url, "kind": "source_statement", "snippet": snippet(d.text, src.start())})
                break
        result, reason = decide(found, entry, selected)
        if result == core.NOT_DETECTED and not docs:
            reason = "no page self-identifying as a privacy notice was found by one-hop discovery"
        if result == core.UNREACHABLE and any(r.parse_error for r in selected):
            reason = (reason or "") + " [" + "; ".join(sorted({r.parse_error for r in selected if r.parse_error})) + "]"
        return result, signals, evidence, reason


class Gdpr13(_GdprNoticeBase):
    METHOD_ID = "csoai.ptp.gdpr-13-controller-identity-contact"
    VERSION = "0.3.0"
    PROVISION_ID = "32016R0679:13"
    PROVISION_REF = "GDPR Art 13(1)(a)"
    TRACE_NAME = "published privacy notice naming the controller with contact details"
    DESCRIPTION = ("One-hop discovery of a self-identifying privacy notice (HTML title/h1 or site anchor text; PDF via "
                   "pdftotext). Either a controller term (not in a DPF/onward-transfer clause, not naming another party) "
                   "with a legal-entity form within 300/400 chars and an email or postal address within 600/1500 chars; "
                   "or a legal entity defined as we/us/our with a postal address near the definition or after the "
                   "entity's own name.")

    def fixture_cases(self):
        from . import fixtures as F
        return super().fixture_cases() + F.gdpr_notice_cases("13")


class Gdpr14(_GdprNoticeBase):
    NEED_SOURCE = True
    METHOD_ID = "csoai.ptp.gdpr-14-controller-contact-and-source"
    VERSION = "0.3.0"
    PROVISION_ID = "32016R0679:14"
    PROVISION_REF = "GDPR Art 14(1)(a) and 14(2)(f)"
    TRACE_NAME = "published privacy notice naming the controller with contact details and the source of data"
    DESCRIPTION = ("gdpr-13 v0.2 rule on the same notice plus a source-of-data statement: first-person (or the defined "
                   "alias) obtain/receive/collect ... data ... from third parties/partners/public sources, third parties "
                   "providing data to us, a passive 'data is obtained from ...' sentence, or a 'Sources of personal "
                   "data:' heading with a source type; rejected when conditional, negated, in rights/template wording "
                   "or inside a list of Art 13/14 information items.")

    def fixture_cases(self):
        from . import fixtures as F
        return super().fixture_cases() + F.gdpr_notice_cases("14")


class Gdpr37(Predicate):
    METHOD_ID = "csoai.ptp.gdpr-37-dpo-contact"
    VERSION = "0.3.0"
    PROVISION_ID = "32016R0679:37"
    PROVISION_REF = "GDPR Art 37(7)"
    TRACE_NAME = "published contact details of the data protection officer"
    DESCRIPTION = ("Entry page, self-identifying privacy notices and up to 2 DPO-anchored links; a "
                   "non-negated DPO term with an email/postal address within 250 before/600 after, or a "
                   "contact/form/mailto link positioned within 50 before/600 after.")

    def fixture_cases(self):
        from . import fixtures as F
        return super().fixture_cases() + F.gdpr37_cases()

    @staticmethod
    def dpo_contact(doc):
        contacts = [h for h in find_contacts(doc.text) if h[1] in ("email", "postal")]
        negated = 0
        for m in DPO.finditer(doc.text):
            at = m.start()
            if inside_email(doc.text, at):
                continue  # 'DPO.office@...' is an address, not a stated DPO designation
            if NEGATION_BEFORE.search(doc.text[max(0, at - 80):at]):
                negated += 1
                continue
            near = rank_contacts(in_window(contacts, at, 250, 600), at, DPO_ROLE)
            if near:
                return {"at": at, "via": near[0][1], "value": near[0][2], "contact_offset": near[0][0],
                        "pointer_basis": near[0][3], "snippet": snippet(doc.text, at)}, negated
            for l in doc.links:
                if is_self_link(l.href, doc.url):
                    continue  # v0.3: a table-of-contents or '#top' link is not a contact
                if at - 50 <= l.offset <= at + 600 and (
                        l.href.startswith("mailto:") or CONTACT_ANCHOR.search(l.text or "")
                        or discovery.href_has_prefix(l.href, CONTACT_LINK_TOKENS)):
                    return {"at": at, "via": "link", "value": l.href, "contact_offset": l.offset,
                            "pointer_basis": "link", "snippet": snippet(doc.text, at)}, negated
        return None, negated

    def evaluate(self, entry_url, rec):
        entry = rec.get(entry_url, "entry")
        entry_doc = discovery.doc_from(entry)
        if entry_doc is None:
            r, why = decide(False, entry, [])
            return r, {}, [], why
        notice_docs, selected, sig = discovery.notice_documents(entry_url, rec, entry, entry_doc)
        docs = [entry_doc] + [d for d in notice_docs if d.url != entry_doc.url]
        extra = []
        for d in list(docs):
            extra += discovery.pick_links(d, DPO_LINK, ("dpo", "datenschutzbeauftragte"), 2,
                                          exclude={x.url for x in docs})
        for url, how in extra[:2]:
            r = rec.get(url, "dpo-candidate")
            selected.append(r)
            d = discovery.doc_from(r)
            if d:
                docs.append(d)
        signals = dict(sig, documents_read=[d.url for d in docs], negated_mentions=0)
        evidence, found = [], False
        for d in docs:
            hit, neg = self.dpo_contact(d)
            signals["negated_mentions"] += neg
            if hit:
                found = True
                evidence.append({"url": d.url, "kind": "dpo_contact", "via": hit["via"],
                                 "value": hit["value"][:120], "term_offset": hit["at"],
                                 "contact_offset": hit.get("contact_offset"), "pointer_basis": hit.get("pointer_basis"),
                                 "snippet": hit["snippet"]})
                break
        result, reason = decide(found, entry, selected)
        return result, signals, evidence, reason
