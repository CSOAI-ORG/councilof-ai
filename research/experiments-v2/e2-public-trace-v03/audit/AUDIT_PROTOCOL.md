# E2 blinded audit: instructions for auditors

**Status: DRAFT.** It becomes binding when the owner assigns the auditors. Audits must not start before the commit that adds this folder is on GitHub (see ANSWER_KEY_COMMITMENT.md).

## What you are doing

You will visit 80 organisations' websites. For each one, you answer three questions:

1. **CVD route.** Does the site tell outsiders how to report a security vulnerability?
2. **Privacy notice with controller details.** Is there a privacy notice that names the organisation responsible for personal data (the "controller") and gives its contact details?
3. **DPO contact.** Is there a contact that the site says is for its Data Protection Officer?

A computer program has already answered the same questions. Your answers are the reference it will be scored against, so they must be your own.

You are recording what an ordinary visitor can find. You are not judging whether the organisation obeys the law. "Not found" does not mean "non-compliant".

## 1. Rules on independence (read before you open any site)

- **Do not look at any machine output.** In practice:
  - Do not open the GitHub pull request CSOAI-ORG/councilof-ai #5263.
  - Do not open the folder `research/experiments-v2/e2-public-trace-v03/` in that repository, except this file and your own sheet.
  - Do not open any Council of AI page, chat or file that discusses E2 results.
  - If you see machine labels by accident, stop and tell the person who assigned you. Do not carry on.
- **Do not use AI tools to find or label anything.** This covers chatbots, AI browser assistants, AI summarisers, and AI search answers. The browser's built-in page translation is allowed for reading only (section 5). Ordinary find-in-page (Ctrl-F or Cmd-F) is allowed.
- **Do not talk to the other auditor** about any site, label or definition until both sheets are handed in. Send questions about the rules to the person who assigned you. Answers that clarify a rule go to both auditors in writing.
- **Do not use a search engine** (Google, Bing and so on) or a site's own search box to find pages. Navigate by links only.
- Sign the statement in section 10 before you hand in.

## 2. Set-up

- Use an ordinary desktop browser in a fresh private or incognito window. Do not log in anywhere.
- Turn off ad blockers and script blockers for the audit.
- Do not use a VPN, proxy or Tor. Work from one network and write its country in the note on your first row, for example `network: IE, home broadband`.
- **Cookie banners:**
  - Choose "reject all" or "necessary only" if offered; otherwise close the banner.
  - If a page will not show its content until you accept, accept and add `accepted cookies` to the note.
- Never submit a form, create an account, or send an email or message to a site.

## 3. Time box

- Target: about 2.5 minutes per site, **3 to 4 hours in total**.
- **Hard cap: 5 minutes per site.** When the cap is reached, record what you have. Mark anything not yet found as NOT_FOUND and write `time cap` in the note.
- You may split the work into at most three sittings within 7 consecutive days. Both auditors' 7-day windows are set by the person who assigned you.
- Work in the row order of your sheet. It is randomised on purpose, and the other auditor has a different order.
- Do not go back to a finished row, except to correct a typing error on the same day.
- Write the minutes you spent on each site in `minutes_spent`, to the nearest half minute.

## 4. Procedure for each site

Open the `entry_url`. That page is the **home page**.

1. **Reachability.** If the home page does not load, follow section 7. Otherwise write `OK` in `site_reach`.
2. **security.txt (no clicks needed).** Type these two addresses directly, replacing the host with the site's host:
   - `https://<host>/.well-known/security.txt`
   - `https://<host>/security.txt`

   A "404 not found" here is normal; carry on.
3. **Look at the home page header, menus and footer** for links such as Privacy, Data protection, Legal, Imprint/Impressum, Contact, Security, Trust, Vulnerability, Responsible disclosure, Cookies. Appendix A lists the same words in other languages.
4. **Follow likely links**, within the click limit below. Use find-in-page with the Appendix A terms on each page you open.

### Click limit

Everything you report must be reachable in **at most 3 clicks from the home page**, plus the two security.txt addresses typed directly.

- **Counts as a click:** following a link or menu item that loads a new page, or opening a linked document (for example a PDF).
- **Does not count:**
  - opening a drop-down menu;
  - dismissing a banner;
  - switching language;
  - scrolling;
  - expanding an accordion or a "read more" section on the same page.
- **Pages on other domains count** if you reached them by a link within the limit. Examples: a group company's privacy notice, a GitHub security policy, a bug-bounty platform page.
- Do not type any other address by hand, and do not guess URLs.

### Redirects and versions

- If the entry URL redirects to another site of the same organisation (a country or language version), that page is the home page.
- If it redirects to a different organisation's site, audit what you land on and write `redirects to other organisation` in the note.
- Use the version the site serves you by default. If it offers English, you may switch to English (this does not count as a click).

## 5. Languages

- The evidence may be in any language. Appendix A lists search terms.
- You may use the browser's built-in page translation to *read* a page. If you do, write `Y` in `translated`; otherwise write `N`.
- **Always quote the original-language text**, not the translation.

## 6. What counts as FOUND: definitions, examples and non-examples

The examples use a made-up organisation, "Exempla GmbH". In the sheet, **replace every email address with `[email]`, every person's name with `[name]`, and every personal phone number with `[phone]`.** Organisation names and organisation postal addresses may be quoted as they appear.

### (a) CVD route: `cvd_label`, `cvd_route`

**The question:** does the site give outsiders a route to report a security vulnerability in the organisation's products, services or systems?

This is the coordinated-vulnerability-disclosure contact that the Cyber Resilience Act (Regulation (EU) 2024/2847) expects: Art 13(8), the Annex I Part II(5) disclosure policy, and the Art 13(17) single point of contact.

**FOUND** if, within the limit, either of these holds:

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
- A GitHub `SECURITY.md`, linked from the site, saying "Please report vulnerabilities through GitHub's private vulnerability reporting".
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

- **E1 – notice:** within the limit, there is a page or PDF that presents itself as the organisation's privacy notice, privacy policy or data-protection information (by its title or main heading).
  - Use the general notice for the website or the organisation.
  - A purpose-specific notice (job applicants, CCTV, one app) counts only when it is the only notice you find. Say so in the note.
  - A cookie-only policy is **not** a privacy notice.
- **E2 – controller named:** the notice says which organisation is responsible for the personal data. That can be by the word "controller", by "we, Exempla GmbH, …", or by "this website is operated by Exempla GmbH, which is responsible for …".
  - A legal name with or without its legal form (GmbH, S.p.A., Ltd, e.V., Foundation …) counts, and so does the name the organisation uses for itself.
  - "We" alone, or a processor or other party named as controller, does not count.
- **E3 – contact details of that controller:** a postal address, an email address or a telephone number.
  - Write the kinds in `gdpr13_contact`, joined with `+`, for example `POSTAL+EMAIL`.
  - Write `gdpr13_where` = `IN_NOTICE` if the details are in the notice itself.
  - Write `LINKED_FROM_NOTICE` if the notice explicitly sends the reader, by a link, to another page holding the controller's details (for example "Controller: see our Imprint"). Follow that link within the limit.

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

**FOUND** if any page within the limit gives a contact channel and explicitly says it is for the **Data Protection Officer**, under that role name in any language (Appendix A).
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

## 7. UNREACHABLE and BLOCKED

**Retry first.** Before recording either label, wait at least 10 minutes and try once more from the same network. Move on to other rows meanwhile.

**Whole site (`site_reach`):**
- **`OK`:** the home page loads. That includes after an automatic "checking your browser" page, or after one simple "I am not a robot" check that you pass.
- **`UNREACHABLE`:**
  - the domain does not resolve;
  - no page appears after 30 seconds;
  - a certificate or TLS error that you would have to override (do not override it);
  - a server error (5xx);
  - a parked or "domain for sale" page (write `parked` in the note).
- **`BLOCKED`:**
  - "access denied", 401 or 403;
  - "too many requests" (429);
  - a geographic block;
  - a challenge that repeats or that you cannot pass.

If `site_reach` is UNREACHABLE or BLOCKED, you may leave the three labels empty: they are read as the same value. Put the error text in the note.

**Single item:** if the site loads but the page that would answer one item fails (after one retry), write `UNREACHABLE` or `BLOCKED` for that item. Put the failing URL in its evidence URL and explain in the note.

## 8. Recording, column by column

| column | what to write |
|---|---|
| `auditor_id` | the short id you were given, on every row |
| `audit_date_utc` | date of the visit, `YYYY-MM-DD` (UTC) |
| `site_reach` | `OK`, `UNREACHABLE` or `BLOCKED` |
| `cvd_label`, `gdpr13_label`, `dpo_label` | `FOUND`, `NOT_FOUND`, `UNREACHABLE` or `BLOCKED`, never empty when `site_reach` is OK |
| `cvd_route` | for a FOUND CVD route: `SECURITY_TXT`, `SECURITY_TXT_EXPIRED`, `POLICY_PAGE`, `PLATFORM_LINK`, `OTHER` (joined with `+`) |
| `gdpr13_contact` | `EMAIL`, `POSTAL`, `PHONE`, `FORM_ONLY`, `NONE` (joined with `+`) |
| `gdpr13_where` | `IN_NOTICE`, `LINKED_FROM_NOTICE` or `NA` |
| `*_evidence_url` | the full address from the address bar of the page holding the evidence; required for every FOUND |
| `*_quote` | at most 25 words copied exactly, in the original language, showing the evidence; with `[email]`, `[name]`, `[phone]` replacements |
| `translated` | `Y` if you used browser translation on this site, else `N` |
| `minutes_spent` | minutes on this site |
| `note` | anything unusual; start with `UNSURE:` and a reason when the definition was hard to apply |

**When unsure, still choose a label.** Pick the one the definition supports, and write `UNSURE: <reason>` in the note. Never leave a label empty because you are unsure.

## 9. Handing in

- Save the sheet as UTF-8 CSV named `auditor_sheet_<1 or 2>_<auditor_id>_filled.csv`.
- Send it only to the person who assigned you, with the signed statement below.
- Do not send it to the other auditor, and do not post it anywhere.

## 10. Independence statement (sign and return with the sheet)

> I, ______________________ (auditor id ______), completed sheet ___ of the E2 audit myself, between ____________ and ____________ (UTC dates).
>
> 1. Before and while labelling, I did not see any machine output for E2. That includes pull request #5263, the E2 results files, and any summary of them. [If I saw any by accident, I reported it at the time and describe it here: ______.]
> 2. I did not use any AI tool to find, read, summarise or label pages, except browser page translation where my sheet says `translated = Y`.
> 3. I did not discuss any site, label or definition with the other auditor before both sheets were handed in.
> 4. I followed this protocol, including the click limit and the time cap, and I noted every deviation in the sheet.
> 5. I have no role in building the method being tested, and no conflict of interest with the organisations audited, other than: ______.
>
> Network country: ______. Signature: ______________________ Date: ____________

## Appendix A: search terms (aids, not definitions)

| item | terms |
|---|---|
| CVD | vulnerability disclosure, coordinated / responsible disclosure, report a vulnerability, security vulnerability, PSIRT, CERT, bug bounty, security.txt; DE Schwachstelle melden, Sicherheitslücke; FR divulgation responsable, signaler une vulnérabilité; IT segnalazione vulnerabilità; ES divulgación responsable, reportar una vulnerabilidad; NL kwetsbaarheid melden; PL zgłoś podatność |
| privacy notice | privacy notice / policy / statement, data protection; DE Datenschutzerklärung, Datenschutzhinweise; FR politique de confidentialité, données personnelles; IT informativa privacy; ES política de privacidad, protección de datos; PT política de privacidade; NL privacyverklaring; PL polityka prywatności; SV integritetspolicy; DA privatlivspolitik; FI tietosuojaseloste; CS ochrana osobních údajů; SL varstvo osebnih podatkov |
| controller | controller; DE Verantwortlicher, verantwortliche Stelle; FR responsable du traitement; IT titolare del trattamento; ES responsable del tratamiento; PT responsável pelo tratamento; NL verwerkingsverantwoordelijke; PL administrator danych; SV personuppgiftsansvarig; DA dataansvarlig; FI rekisterinpitäjä; CS správce; SL upravljavec |
| DPO | Data Protection Officer, DPO; DE Datenschutzbeauftragte(r), DSB; FR délégué(e) à la protection des données, DPD; IT responsabile della protezione dei dati, RPD; ES delegado de protección de datos; PT encarregado de proteção de dados; NL functionaris voor gegevensbescherming; PL inspektor ochrony danych, IOD; SV dataskyddsombud; DA databeskyttelsesrådgiver; FI tietosuojavastaava; CS pověřenec pro ochranu osobních údajů; SL pooblaščenec za varstvo osebnih podatkov |

Measurement, not certification.
