# E2 blinded audit: instructions for auditors

**Status: DRAFT.** It becomes binding when the owner assigns the auditors. Audits must not start before the commit that adds this folder is on GitHub (see ANSWER_KEY_COMMITMENT.md).

**Version 2 (5 Dec 2026, owner ruling, before any audit): auditors label the FETCHED BYTES of 3 Dec 2026, not the live sites.** See DEVIATIONS.md.

## What you are doing

You will receive a private bundle with the web pages that were fetched from 80 organisations' websites on 3 Dec 2026. For each site, you answer three questions **about those pages only**:

1. **CVD route.** Do the pages tell outsiders how to report a security vulnerability?
2. **Privacy notice with controller details.** Is there a privacy notice that names the organisation responsible for personal data (the "controller") and gives its contact details?
3. **DPO contact.** Is there a contact that the pages say is for the Data Protection Officer?

A computer program has already answered the same questions from the same bytes. Your answers are the reference it will be scored against, so they must be your own.

You are recording what the fetched pages show. You are not judging whether the organisation obeys the law. "Not found" does not mean "non-compliant".

## 1. Rules on independence (read before you open the bundle)

- **Do not look at any machine output.** In practice:
  - Do not open the GitHub pull request CSOAI-ORG/councilof-ai #5263.
  - Do not open the folder `research/experiments-v2/e2-public-trace-v03/` in that repository.
  - Do not open any Council of AI page, chat or file that discusses E2 results.
  - Your bundle contains no machine output. If you see machine labels anywhere by accident, stop and tell the person who assigned you. Do not carry on.
- **Do not visit the live websites.** Judge only the bundle. The sites may have changed since 3 Dec.
- **Do not use AI tools to find or label anything.** This covers chatbots, AI browser assistants, AI summarisers, and AI search answers. The browser's built-in page translation is allowed for reading only (section 5). Ordinary find-in-page (Ctrl-F or Cmd-F) and a text editor's search are allowed.
- **Do not talk to the other auditor** about any site, label or definition until both sheets are handed in. Send questions about the rules to the person who assigned you. Answers that clarify a rule go to both auditors in writing.
- **Keep the bundle private.** It contains third-party pages with contact details. Do not copy it to cloud storage, upload it or share it, and delete it after you hand in.
- Sign the statement in section 10 before you hand in.

## 2. Set-up

- Unpack the bundle (`e2_audit_bundle_auditor_<n>.tar.gz`) into a local folder.
- `README_BUNDLE.txt` lists your rows in order, and `sites/<site_key>/` holds one folder per site. The `site_key` matches your sheet.
- **In each site folder:**
  - `index.html` (or `index.txt`) lists every request made for that site on 3 Dec: the requested URL, final URL, HTTP status, content type, size, whether the body was truncated, the fetch time and any transport error. `file` names the local copy; it is empty when nothing came back.
  - `pNN.view.html` is the page for viewing in a browser. Scripts, frames, forms and refreshes are removed, every network load is blocked, and web links are disabled, so pictures and some layout are missing.
  - `pNN.txt` is the visible text of the page, with link targets shown in angle brackets `<...>`. For PDFs it is the extracted text.
    - Some pages keep their text inside embedded page data, which a browser shows only when the site's scripts run. That text is appended under `==== Text inside embedded page data ... ====`. It counts as on the page when it is ordinary page content (sentences, headings, contact details); write `page data` in the note when you rely on it.
  - `raw/` holds the exact bytes fetched (`.html.txt` or `.body.txt` opens as plain text; PDFs as `.pdf`). Use these when the other views look incomplete.
- Use any browser or text editor. You do not need a network connection; working offline is fine and preferred.
- Email addresses in the pages are left intact, because you need them to judge a contact. **In your sheet you still replace them with `[email]`** (section 6).

## 3. Time box

- Target: about 2.5 minutes per site, **3 to 4 hours in total**.
- **Hard cap: 5 minutes per site.** When the cap is reached, record what you have. Mark anything not yet found as NOT_FOUND and write `time cap` in the note.
- You may split the work into at most three sittings within 7 consecutive days. Both auditors' 7-day windows are set by the person who assigned you.
- Work in the row order of your sheet. It is randomised on purpose, and the other auditor has a different order.
- Do not go back to a finished row, except to correct a typing error on the same day.
- Write the minutes you spent on each site in `minutes_spent`, to the nearest half minute.

## 4. Procedure for each site

1. Open `sites/<site_key>/index.html` and look at every request listed. Judge **all** pages in the folder, not only the home page. The first page (p01) is the home page whenever the home page returned bytes.
2. Set `site_reach` (section 7).
3. Look at the security.txt requests (`/.well-known/security.txt`, `/security.txt`), if any came back with a file.
4. Read the other pages. Use find-in-page or your editor's search with the Appendix A terms, in `pNN.txt` and, when needed, in `raw/`.
5. Record each item from what the pages show (section 6).

**Scope.** "Found" means **found in the pages of that site's bundle**. There is no click limit; every page in the folder counts, whichever order it was fetched in. A page that the bundle does not contain does not count, even when a page links to it. In that case write `linked page not in bundle` in the note.

## 5. Languages

- The evidence may be in any language. Appendix A lists search terms.
- You may use the browser's built-in page translation (or paste a short passage into an ordinary translation service, not an AI chatbot) to *read* a page. If you do, write `Y` in `translated`; otherwise write `N`.
- **Always quote the original-language text**, not the translation.

## 6. What counts as FOUND: definitions, examples and non-examples

The examples use a made-up organisation, "Exempla GmbH". In the sheet, **replace every email address with `[email]`, every person's name with `[name]`, and every personal phone number with `[phone]`.** Organisation names and organisation postal addresses may be quoted as they appear.

### (a) CVD route: `cvd_label`, `cvd_route`

**The question:** does the site give outsiders a route to report a security vulnerability in the organisation's products, services or systems?

This is the coordinated-vulnerability-disclosure contact that the Cyber Resilience Act (Regulation (EU) 2024/2847) expects: Art 13(8), the Annex I Part II(5) disclosure policy, and the Art 13(17) single point of contact.

**FOUND** if the bundle shows either of these:

- **security.txt:** a security.txt file at one of the two addresses has at least one `Contact:` line.
  - Write `cvd_route` = `SECURITY_TXT`.
  - If its `Expires:` date is already past, write `SECURITY_TXT_EXPIRED` instead.
- **Reporting page:** a page or document tells outsiders how to report a security vulnerability *and* gives a channel for it. A channel is an email address, a web form, a link to a disclosure platform (for example HackerOne, Bugcrowd, Intigriti, YesWeHack), or a repository's private vulnerability-reporting feature.
  - Write `cvd_route` = `POLICY_PAGE`, or `PLATFORM_LINK` when the channel is a platform.
  - Use `OTHER` for anything else that meets the definition, and explain it in the note.
  - If there are several routes, join them with `+`, for example `SECURITY_TXT+POLICY_PAGE`.

**Examples (FOUND):**
- A security.txt reading `Contact: mailto:[email]` and `Expires: 2027-06-30T00:00:00Z`.
- A "Responsible disclosure" page: "If you believe you have found a security vulnerability in an Exempla product, please report it to [email]. We will acknowledge within 5 working days."
- A GitHub `SECURITY.md` page in the bundle saying "Please report vulnerabilities through GitHub's private vulnerability reporting".
- A PSIRT page with a "Report a vulnerability" form.

**Non-examples (NOT_FOUND unless something else qualifies):**
- A "Product security" or "Trust centre" page that describes security features but gives no reporting channel.
- A general contact form that does not mention vulnerabilities.
- "Report phishing or fraud" pages, which are about scams impersonating the organisation, not vulnerabilities.
- A news article, blog post or advisory list about a vulnerability, without a reporting channel.
- "Customers: contact your account manager", or a channel behind a login.
- A `security@` address shown in an unrelated context, such as building security.

### (b) Privacy notice naming the controller with contact details: `gdpr13_label`, `gdpr13_contact`, `gdpr13_where`

This is the information in GDPR Art 13(1)(a): the identity and the contact details of the controller, given in a published privacy notice. **Only these minimum elements are checked.** Purposes, legal bases, rights and retention are *not* checked.

**FOUND** only if all three hold:

- **E1 – notice:** the bundle holds a page or PDF that presents itself as the organisation's privacy notice, privacy policy or data-protection information (by its title or main heading).
  - Use the general notice for the website or the organisation.
  - A purpose-specific notice (job applicants, CCTV, one app) counts only when it is the only notice you find. Say so in the note.
  - A cookie-only policy is **not** a privacy notice.
- **E2 – controller named:** the notice says which organisation is responsible for the personal data. That can be by the word "controller", by "we, Exempla GmbH, …", or by "this website is operated by Exempla GmbH, which is responsible for …".
  - A legal name with or without its legal form (GmbH, S.p.A., Ltd, e.V., Foundation …) counts, and so does the name the organisation uses for itself.
  - "We" alone, or a processor or other party named as controller, does not count.
- **E3 – contact details of that controller:** a postal address, an email address or a telephone number.
  - Write the kinds in `gdpr13_contact`, joined with `+`, for example `POSTAL+EMAIL`.
  - Write `gdpr13_where` = `IN_NOTICE` if the details are in the notice itself.
  - Write `LINKED_FROM_NOTICE` if the notice explicitly sends the reader, by a link, to another page holding the controller's details (for example "Controller: see our Imprint"). That page must be in the bundle; otherwise the label is NOT_FOUND with the note `linked page not in bundle`.

**Recording other outcomes:**
- If the notice names the controller but the only contact is a web form, write `gdpr13_contact` = `FORM_ONLY` and the label `NOT_FOUND`.
- If there is no contact, write `NONE`. If there is no notice, leave `gdpr13_contact` empty and write `gdpr13_where` = `NA`.
- Contact details given only for the DPO are **not** controller contact details (NOT_FOUND, with a note).

**Examples (FOUND):**
- "The controller within the meaning of the GDPR is Exempla GmbH, Musterstraße 1, 10115 Berlin, Germany, [email]." → `POSTAL+EMAIL`, `IN_NOTICE`.
- "Exempla S.p.A. ('we') … You can write to us at Via Esempio 5, 00100 Roma." → `POSTAL`, `IN_NOTICE`.
- "Controller: Exempla GmbH, see Imprint" linking to an imprint page with the address → `POSTAL`, `LINKED_FROM_NOTICE`.

**Non-examples (NOT_FOUND):**
- A notice that says "we" throughout and never names the organisation.
- "Contact us using the form" as the only contact (`FORM_ONLY`).
- "The controller is the company named in the imprint" with no link to it.
- A cookie banner or cookie policy only.

### (c) DPO contact: `dpo_label`

This is GDPR Art 37(7): the published contact details of the data protection officer.

**FOUND** if any page in the bundle gives a contact channel and explicitly says it is for the **Data Protection Officer**, under that role name in any language (Appendix A).
- A contact channel is an email address, postal address, web form or telephone number.
- The DPO's name is not needed.
- The mailbox may be shared with other uses, as long as the text says the DPO can be reached there.
- A group DPO counts if the notice says the group DPO is responsible for this organisation.

**Examples (FOUND):**
- "You can contact our Data Protection Officer at [email]."
- "Datenschutzbeauftragter: Exempla GmbH, z. Hd. Datenschutzbeauftragter, Musterstraße 1, 10115 Berlin."
- "DPO: [name], [email]."

**Non-examples (NOT_FOUND, with a note saying which):**
- "Contact our privacy team at [email]" with no DPO designation.
- "We have not appointed a data protection officer."
- A "Data Protection Lead", "Privacy Officer" or "Chief Privacy Officer" not called a DPO.
- An EU representative under GDPR Art 27.
- A DPO named with no contact channel (`named, no contact`).

## 7. UNREACHABLE and BLOCKED (judged from the bundle)

There is no retrying: the bundle is all there is.

**Whole site (`site_reach`):**
- **`OK`:** the bundle holds at least one readable page of the site: an ordinary page, a 404 page of the site itself, or a security.txt file.
- **`UNREACHABLE`:** the bundle holds no bytes for the site (transport errors such as a timeout, DNS or certificate error), or only server errors (5xx), empty bodies or a parked/"domain for sale" page. Write the error in the note.
- **`BLOCKED`:** every page with bytes is an access-denied page (401, 403), a "too many requests" page (429), or a bot-challenge page ("Just a moment…", "checking your browser", "enable JavaScript and cookies", a captcha).

If `site_reach` is UNREACHABLE or BLOCKED, you may leave the three labels empty: they are read as the same value. Put the reason in the note.

**Single item:** the site is `OK`, but the one page that would most likely answer an item is an access-denied or challenge page (`BLOCKED`) or came back with no bytes (`UNREACHABLE`). For example, the only privacy page in the folder may be a 403 page. In that case write that label for the item, put the page's URL in its evidence URL, and explain in the note. Otherwise the item is FOUND or NOT_FOUND from the readable pages.

## 8. Recording, column by column

| column | what to write |
|---|---|
| `auditor_id` | the short id you were given, on every row |
| `audit_date_utc` | date you labelled the site, `YYYY-MM-DD` (UTC) |
| `site_reach` | `OK`, `UNREACHABLE` or `BLOCKED` |
| `cvd_label`, `gdpr13_label`, `dpo_label` | `FOUND`, `NOT_FOUND`, `UNREACHABLE` or `BLOCKED`, never empty when `site_reach` is OK |
| `cvd_route` | for a FOUND CVD route: `SECURITY_TXT`, `SECURITY_TXT_EXPIRED`, `POLICY_PAGE`, `PLATFORM_LINK`, `OTHER` (joined with `+`) |
| `gdpr13_contact` | `EMAIL`, `POSTAL`, `PHONE`, `FORM_ONLY`, `NONE` (joined with `+`) |
| `gdpr13_where` | `IN_NOTICE`, `LINKED_FROM_NOTICE` or `NA` |
| `*_evidence_url` | the page's `final_url` from `index.html` (its `requested_url` if final is empty), copied exactly; required for every FOUND. Put the file id (e.g. `p03`) at the start of the note |
| `*_quote` | at most 25 words copied exactly, in the original language, showing the evidence; with `[email]`, `[name]`, `[phone]` replacements |
| `translated` | `Y` if you used browser translation on this site, else `N` |
| `minutes_spent` | minutes on this site |
| `note` | anything unusual; start with `UNSURE:` and a reason when the definition was hard to apply |

**When unsure, still choose a label.** Pick the one the definition supports, and write `UNSURE: <reason>` in the note. Never leave a label empty because you are unsure.

## 9. Handing in

- Save the sheet as UTF-8 CSV named `auditor_sheet_<1 or 2>_<auditor_id>_filled.csv`.
- Send it only to the person who assigned you, with the signed statement below.
- Then delete the bundle and any copies of it.
- Do not send it to the other auditor, and do not post it anywhere.

## 10. Independence statement (sign and return with the sheet)

> I, ______________________ (auditor id ______), completed sheet ___ of the E2 audit myself, between ____________ and ____________ (UTC dates).
>
> 1. I labelled only the pages in my bundle and did not visit the live websites. Before and while labelling, I did not see any machine output for E2. That includes pull request #5263, the E2 results files, and any summary of them. [If I saw any by accident, I reported it at the time and describe it here: ______.]
> 2. I did not use any AI tool to find, read, summarise or label pages, except browser page translation where my sheet says `translated = Y`.
> 3. I did not discuss any site, label or definition with the other auditor before both sheets were handed in.
> 4. I followed this protocol, including the time cap, and I noted every deviation in the sheet.
> 5. I kept the bundle private, did not upload or share it, and deleted it after handing in.
> 6. I have no role in building the method being tested, and no conflict of interest with the organisations audited, other than: ______.
>
> Signature: ______________________ Date: ____________

## Appendix A: search terms (aids, not definitions)

| item | terms |
|---|---|
| CVD | vulnerability disclosure, coordinated / responsible disclosure, report a vulnerability, security vulnerability, PSIRT, CERT, bug bounty, security.txt; DE Schwachstelle melden, Sicherheitslücke; FR divulgation responsable, signaler une vulnérabilité; IT segnalazione vulnerabilità; ES divulgación responsable, reportar una vulnerabilidad; NL kwetsbaarheid melden; PL zgłoś podatność |
| privacy notice | privacy notice / policy / statement, data protection; DE Datenschutzerklärung, Datenschutzhinweise; FR politique de confidentialité, données personnelles; IT informativa privacy; ES política de privacidad, protección de datos; PT política de privacidade; NL privacyverklaring; PL polityka prywatności; SV integritetspolicy; DA privatlivspolitik; FI tietosuojaseloste; CS ochrana osobních údajů; SL varstvo osebnih podatkov |
| controller | controller; DE Verantwortlicher, verantwortliche Stelle; FR responsable du traitement; IT titolare del trattamento; ES responsable del tratamiento; PT responsável pelo tratamento; NL verwerkingsverantwoordelijke; PL administrator danych; SV personuppgiftsansvarig; DA dataansvarlig; FI rekisterinpitäjä; CS správce; SL upravljavec |
| DPO | Data Protection Officer, DPO; DE Datenschutzbeauftragte(r), DSB; FR délégué(e) à la protection des données, DPD; IT responsabile della protezione dei dati, RPD; ES delegado de protección de datos; PT encarregado de proteção de dados; NL functionaris voor gegevensbescherming; PL inspektor ochrony danych, IOD; SV dataskyddsombud; DA databeskyttelsesrådgiver; FI tietosuojavastaava; CS pověřenec pro ochranu osobních údajů; SL pooblaščenec za varstvo osebnih podatkov |

Measurement, not certification.
