/** "Start here" funnel band: three distinct first steps for a reader who has read the
 *  proposition and the results surface but does not yet know which door is theirs.
 *  Orientation only - picking a sector is not a compliance verdict, and the counts
 *  stay off this band on purpose (each surface carries its own scope). */
export default function HomeStartHere() {
  const STEPS = [
    {
      k: "01",
      title: "Ask the Council",
      href: "/try",
      body:
        "Describe the system you build or buy in plain words. The Council of AI routes it and answers with the frameworks that reach it, each with its scope and open questions visible.",
      cta: "Bring your system",
      primary: true,
    },
    {
      k: "02",
      title: "Find your sector",
      href: "/sectors",
      body:
        "Open the sector atlas and pick the domain you work in. Each sector resolves to the frameworks that bind it and the risk tier it carries, so you can see what governs what before you commit.",
      cta: "Open the atlas",
      primary: false,
    },
    {
      k: "03",
      title: "Take the playbook",
      href: "/playbooks",
      body:
        "Read the sector playbook for the work in front of you: what to evidence, in what order, and which obligations are already measured rather than asserted.",
      cta: "Read the playbooks",
      primary: false,
    },
  ];

  return (
    <div className="section-shell pt-10" data-testid="home-start-here-band">
      <div className="surface-raised border border-border rounded-lg p-6 sm:p-8">
        <h2 className="text-xl font-bold mb-2">Start here</h2>
        <p className="text-muted-foreground text-sm mb-6 max-w-2xl">
          Three distinct first steps, depending on what you already know. None of them
          is a compliance verdict - each one shows its own scope, sources and what is
          still open.
        </p>

        <ol className="grid gap-4 sm:grid-cols-3 list-none p-0 m-0">
          {STEPS.map((s) => (
            <li
              key={s.k}
              className="flex flex-col rounded-lg border border-border p-5 h-full"
            >
              <span className="font-mono text-[11px] font-bold tracking-[2px] text-muted-foreground">
                {s.k}
              </span>
              <h3 className="mt-2 text-lg font-semibold">{s.title}</h3>
              <p className="mt-2 text-sm text-muted-foreground flex-1">{s.body}</p>
              <a
                href={s.href}
                className={
                  "mt-4 inline-flex items-center self-start rounded-lg px-4 py-2 text-sm font-semibold transition " +
                  (s.primary
                    ? "bg-primary text-primary-foreground hover:opacity-90"
                    : "border border-border hover:bg-muted")
                }
              >
                {s.cta} →
              </a>
            </li>
          ))}
        </ol>

        <p className="mt-5 text-xs text-muted-foreground">
          Prefer to read the evidence first? Go straight to{" "}
          <a href="/board/" className="underline underline-offset-4 hover:text-primary">
            the board
          </a>{" "}
          or{" "}
          <a href="/gspc-verify/" className="underline underline-offset-4 hover:text-primary">
            verify a measurement record
          </a>
          .
        </p>
      </div>
    </div>
  );
}
