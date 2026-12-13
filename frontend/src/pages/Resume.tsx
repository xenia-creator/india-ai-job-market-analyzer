import { useRef, useState } from "react";
import { api } from "../api/client";
import type { ResumeAnalysis, RoleMatch } from "../api/types";
import { Icon } from "../components/Icon";
import {
  Callout,
  Card,
  Chip,
  Empty,
  ErrorState,
  Loading,
  PageHeader,
  ProgressBar,
  SegmentedControl,
  Tip,
} from "../components/ui";
import { fmtInt, fmtNum, fmtPct, titleCase } from "../lib/format";

const MAX_BYTES = 5 * 1024 * 1024;
const SHOW_HAVE = 10;

function DropZone({ onFile, busy }: { onFile: (file: File) => void; busy: boolean }) {
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  return (
    <div
      className={dragging ? "dropzone dragging" : "dropzone"}
      role="button"
      tabIndex={0}
      aria-label="Upload a resume PDF"
      onClick={() => input.current?.click()}
      onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        const file = e.dataTransfer.files[0];
        if (file) onFile(file);
      }}
    >
      <div className="dropzone-icon">
        <Icon name="upload" size={20} />
      </div>
      <div style={{ fontWeight: 500 }}>
        {busy ? "Reading your resume…" : "Drop your resume here, or click to choose a file"}
      </div>
      <div className="xs muted">PDF only, up to 5 MB, with selectable text (not a scan)</div>
      <input
        ref={input}
        type="file"
        accept="application/pdf,.pdf"
        hidden
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onFile(file);
          e.target.value = "";
        }}
      />
    </div>
  );
}

function MatchCard({ match, rank }: { match: RoleMatch; rank: number }) {
  const extra = match.matched_skills.length - SHOW_HAVE;
  return (
    <Card
      title={
        <span className="row">
          <span className="muted num">{rank}.</span> {titleCase(match.role)}
        </span>
      }
      subtitle={`${match.role_family} · profile from ${fmtInt(match.role_postings)} postings`}
    >
      <div className="stack" style={{ gap: "var(--space-4)" }}>
        <div className="stack" style={{ gap: "var(--space-2)" }}>
          <div className="spread">
            <Tip
              tip={
                <>
                  Share of this role's typical skill demand your resume covers (skills weighted by
                  how often postings ask for them). Ranking uses the weighted Jaccard score:{" "}
                  <b>{fmtNum(match.score, 3)}</b>.
                </>
              }
            >
              <span className="small secondary">Skill coverage</span>
            </Tip>
            <span className="num" style={{ fontSize: "var(--text-xl)", fontWeight: 600 }}>
              {fmtPct(match.coverage, 0)}
            </span>
          </div>
          <ProgressBar value={match.coverage} label={`Skill coverage for ${match.role}`} />
        </div>

        <div className="stack" style={{ gap: "var(--space-2)" }}>
          <div className="section-label">You have</div>
          {match.matched_skills.length === 0 ? (
            <span className="xs muted">None of this role's common skills</span>
          ) : (
            <div className="row">
              {match.matched_skills.slice(0, SHOW_HAVE).map((s) => (
                <Chip key={s.skill} accent>
                  {s.skill}
                </Chip>
              ))}
              {extra > 0 && <span className="xs muted">+{extra} more</span>}
            </div>
          )}
        </div>

        <div className="stack" style={{ gap: "var(--space-2)" }}>
          <div className="section-label">To add, most asked first</div>
          <div className="row">
            {match.missing_skills.map((s, i) => (
              <Chip key={s.skill} meta={fmtPct(s.share, 0)}>
                <span className="muted num">{i + 1}</span> {s.skill}
              </Chip>
            ))}
          </div>
          <div className="xs muted">% = share of this role's postings that ask for the skill</div>
        </div>
      </div>
    </Card>
  );
}

function WhyTable({ matches }: { matches: RoleMatch[] }) {
  const [role, setRole] = useState(matches[0].role);
  const match = matches.find((m) => m.role === role) ?? matches[0];
  return (
    <Card
      title="Why these skills"
      subtitle="Association rules from job postings that point to this role's skills to add: postings with the skills you have usually also ask for these. Ranked by confidence."
      actions={
        <SegmentedControl
          label="Role"
          value={role}
          onChange={setRole}
          options={matches.map((m) => ({ value: m.role, label: titleCase(m.role) }))}
        />
      }
      flush
    >
      {match.rules.length === 0 ? (
        <Empty>
          No strong co-occurrence rule for these gaps. The skills to add above are ranked by how
          often this role's postings ask for them.
        </Empty>
      ) : (
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Because you have</th>
                <th>postings usually also ask for</th>
                <th className="right">Confidence</th>
                <th className="right">Lift</th>
                <th>Mined on</th>
              </tr>
            </thead>
            <tbody>
              {match.rules.map((r) => (
                <tr key={r.scope + r.antecedent.join() + r.consequent.join()}>
                  <td>
                    <div className="row">
                      {r.antecedent.map((s) => (
                        <Chip key={s} accent>
                          {s}
                        </Chip>
                      ))}
                    </div>
                  </td>
                  <td>
                    <div className="row">
                      {r.consequent.map((s) => (
                        <Chip key={s}>{s}</Chip>
                      ))}
                    </div>
                  </td>
                  <td className="right">{fmtPct(r.confidence, 0)}</td>
                  <td className="right">{fmtNum(r.lift, 1)}</td>
                  <td>
                    <span className="badge">{r.scope === "ALL" ? "all postings" : `${r.scope} roles`}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

function Results({ result }: { result: ResumeAnalysis }) {
  return (
    <>
      <Card title={`Skills found (${result.skills.length})`} subtitle="Matched against the same skill vocabulary and aliases as the job postings">
        <div className="row">
          {result.skills.map((s) => (
            <Chip key={s}>{s}</Chip>
          ))}
        </div>
      </Card>
      <div className="grid grid-3" style={{ alignItems: "start" }}>
        {result.matches.map((m, i) => (
          <MatchCard key={m.role} match={m} rank={i + 1} />
        ))}
      </div>
      <WhyTable key={result.matches.map((m) => m.role).join()} matches={result.matches} />
      {result.excluded_roles.length > 0 && (
        <Callout tone="info">
          Not matched:{" "}
          {result.excluded_roles.map((r) => `${titleCase(r.role)} (${fmtInt(r.postings)} postings)`).join(", ")}.
          A role needs at least {result.min_role_postings} postings for a stable skill profile.
        </Callout>
      )}
    </>
  );
}

/** Fictional one-page resume in frontend/public (no real person's data). */
const SAMPLE_URL = "/sample-resume.pdf";

export function ResumePage() {
  const [fileName, setFileName] = useState<string | null>(null);
  const [result, setResult] = useState<ResumeAnalysis | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function trySample() {
    setError(null);
    try {
      const response = await fetch(SAMPLE_URL);
      if (!response.ok) throw new Error("Could not load the sample resume.");
      const blob = await response.blob();
      await analyse(new File([blob], "sample-resume.pdf", { type: "application/pdf" }));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function analyse(file: File) {
    setError(null);
    setResult(null);
    if (!file.name.toLowerCase().endsWith(".pdf") && file.type !== "application/pdf") {
      setError("Please choose a PDF file.");
      return;
    }
    if (file.size > MAX_BYTES) {
      setError("The PDF is larger than 5 MB.");
      return;
    }
    setFileName(file.name);
    setBusy(true);
    try {
      setResult(await api.analyzeResume(file));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Resume Check"
        subtitle="See which data and AI/ML roles your skills fit, what to learn next, and the job-market patterns behind each suggestion."
      />
      <div className="grid grid-main-side" style={{ alignItems: "start" }}>
        <Card title="Upload resume">
          <div className="stack">
            <DropZone onFile={analyse} busy={busy} />
            <div className="spread">
              {fileName && !error ? (
                <div className="row small secondary">
                  <Icon name="file" /> {fileName}
                </div>
              ) : (
                <span className="xs muted">No resume handy? Use a fictional sample.</span>
              )}
              <div className="row">
                <a className="btn sm" href={SAMPLE_URL} target="_blank" rel="noreferrer">
                  View sample
                </a>
                <button type="button" className="btn primary sm" onClick={trySample} disabled={busy}>
                  Try a sample resume
                </button>
              </div>
            </div>
          </div>
        </Card>
        <Callout tone="info">
          <strong>Nothing is stored.</strong> The PDF is read in memory on the server, its skills
          are extracted and compared, and then it is discarded. No file, text or personal detail is
          saved or logged.
        </Callout>
      </div>
      {busy && (
        <div className="grid grid-3">
          {[0, 1, 2].map((i) => (
            <div className="card" key={i}>
              <div className="card-body">
                <Loading rows={5} />
              </div>
            </div>
          ))}
        </div>
      )}
      {error && (
        <Card>
          <ErrorState message={error} />
        </Card>
      )}
      {result && <Results result={result} />}
    </>
  );
}
