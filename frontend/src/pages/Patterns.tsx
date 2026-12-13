import { useState } from "react";
import { api } from "../api/client";
import type { Scope } from "../api/types";
import {
  Async,
  Card,
  Chip,
  Empty,
  PageHeader,
  SegmentedControl,
  Select,
  Toggle,
} from "../components/ui";
import { useApi } from "../hooks/useApi";
import { fmtInt, fmtNum, fmtPct } from "../lib/format";

const SCOPES: { value: Scope; label: string }[] = [
  { value: "ALL", label: "All postings" },
  { value: "AI & ML", label: "AI & ML roles" },
  { value: "Data", label: "Data roles" },
];

function RulesTable({ scope }: { scope: Scope }) {
  const [skill, setSkill] = useState("");
  const [limit, setLimit] = useState("25");
  const [minLift, setMinLift] = useState("1.5");
  const [hideUmbrella, setHideUmbrella] = useState(true);
  const skills = useApi(() => api.itemsets(scope, 1, 200), [scope]);
  const rules = useApi(
    () => api.rules(scope, skill || null, Number(minLift), Number(limit), hideUmbrella),
    [scope, skill, minLift, limit, hideUmbrella],
  );

  const skillOptions = [
    { value: "", label: "Any skill" },
    ...(skills.data ?? [])
      .filter((i) => i.size === 1)
      .map((i) => i.items[0])
      .sort()
      .map((s) => ({ value: s, label: s })),
  ];

  return (
    <Card
      title="Association rules"
      subtitle={
        rules.data
          ? `Sorted by lift. Thresholds: support ≥ ${fmtPct(rules.data.min_support, 0)}, confidence ≥ ${fmtPct(rules.data.min_confidence, 0)}, lift ≥ ${rules.data.min_lift}`
          : "Sorted by lift"
      }
      actions={
        <>
          <Toggle
            checked={hideUmbrella}
            onChange={setHideUmbrella}
            label="Hide umbrella skills"
          />
          <Select label="If the posting has" value={skill} options={skillOptions} onChange={setSkill} />
          <Select
            label="Minimum lift"
            value={minLift}
            onChange={setMinLift}
            options={["1.5", "2", "3", "5"].map((v) => ({ value: v, label: `≥ ${v}` }))}
          />
          <Select
            label="Show"
            value={limit}
            onChange={setLimit}
            options={["10", "25", "50", "100"].map((v) => ({ value: v, label: `Top ${v}` }))}
          />
        </>
      }
      flush
    >
      <Async state={rules} rows={8}>
        {(data) => {
          const kept = data.total_rules - (hideUmbrella ? data.umbrella_only_rules : 0);
          const summary = (
            <p className="small secondary" style={{ padding: "var(--space-3) var(--space-5) 0" }}>
              {fmtInt(kept)} of {fmtInt(data.total_rules)} rules
              {hideUmbrella
                ? `; ${fmtInt(data.umbrella_only_rules)} hidden that link only umbrella terms (AI, machine learning, deep learning, NLP, data science)`
                : ""}
              .
            </p>
          );
          if (data.rules.length === 0)
            return (
              <>
                {summary}
                <Empty>No rule meets these thresholds. Lower the minimum lift or pick another skill.</Empty>
              </>
            );
          const maxLift = Math.max(...data.rules.map((r) => r.lift));
          return (
            <>
            {summary}
            <div className="table-wrap">
              <table className="data">
                <thead>
                  <tr>
                    <th style={{ width: 36 }}>#</th>
                    <th>If a posting asks for</th>
                    <th>then it also asks for</th>
                    <th className="right">Support</th>
                    <th className="right">Confidence</th>
                    <th className="right">Lift</th>
                  </tr>
                </thead>
                <tbody>
                  {data.rules.map((r, i) => (
                    <tr key={r.antecedent.join() + "→" + r.consequent.join()}>
                      <td className="muted num">{i + 1}</td>
                      <td>
                        <div className="row">
                          {r.antecedent.map((s) => (
                            <Chip key={s}>{s}</Chip>
                          ))}
                        </div>
                      </td>
                      <td>
                        <div className="row">
                          {r.consequent.map((s) => (
                            <Chip key={s} accent>
                              {s}
                            </Chip>
                          ))}
                        </div>
                      </td>
                      <td className="right">{fmtPct(r.support)}</td>
                      <td className="right">{fmtPct(r.confidence, 0)}</td>
                      <td className="right">
                        <div className="inline-bar">
                          <span className="num">{fmtNum(r.lift, 2)}</span>
                          <div className="progress">
                            <span style={{ width: `${(r.lift / maxLift) * 100}%` }} />
                          </div>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            </>
          );
        }}
      </Async>
    </Card>
  );
}

function Itemsets({ scope }: { scope: Scope }) {
  const state = useApi(() => api.itemsets(scope, 2, 10), [scope]);
  return (
    <Card title="Most frequent skill sets" subtitle="Two or more skills asked for together" flush>
      <Async state={state} rows={6}>
        {(items) =>
          items.length === 0 ? (
            <Empty>No frequent sets of two or more skills.</Empty>
          ) : (
            <table className="data">
              <thead>
                <tr>
                  <th>Skills</th>
                  <th className="right">Postings</th>
                  <th className="right">Support</th>
                </tr>
              </thead>
              <tbody>
                {items.map((i) => (
                  <tr key={i.items.join()}>
                    <td>
                      <div className="row">
                        {i.items.map((s) => (
                          <Chip key={s}>{s}</Chip>
                        ))}
                      </div>
                    </td>
                    <td className="right">{fmtInt(i.support_count)}</td>
                    <td className="right">{fmtPct(i.support)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )
        }
      </Async>
    </Card>
  );
}

function Validation() {
  const state = useApi(api.validation, []);
  return (
    <Card
      title="Our Apriori vs mlxtend"
      subtitle="Same transactions, three support levels: same itemsets and supports?"
      flush
    >
      <Async state={state} rows={6} isEmpty={(runs) => runs.length === 0} empty="No mining results yet: run python -m mining.run.">
        {(runs) => (
          <table className="data">
            <thead>
              <tr>
                <th>Algorithm</th>
                <th className="right">Min support</th>
                <th className="right">Itemsets</th>
                <th className="right">Runtime</th>
                <th>Result</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.algorithm + r.min_support}>
                  <td>{r.algorithm.replace("_", " ")}</td>
                  <td className="right">{fmtPct(r.min_support)}</td>
                  <td className="right">{fmtInt(r.itemsets)}</td>
                  <td className="right">{fmtInt(r.runtime_ms)} ms</td>
                  <td>
                    {r.matches_own ? (
                      <span className="badge accent">matches</span>
                    ) : (
                      <span className="badge warning">differs</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Async>
    </Card>
  );
}

export function PatternsPage() {
  const [scope, setScope] = useState<Scope>("ALL");
  return (
    <>
      <PageHeader
        title="Skill Patterns"
        subtitle="Frequent skill sets and association rules mined with our own Apriori. Lift above 1 means two skills appear together more often than chance."
        actions={<SegmentedControl label="Scope" options={SCOPES} value={scope} onChange={setScope} />}
      />
      <RulesTable key={scope} scope={scope} />
      <div className="grid grid-2" style={{ alignItems: "start" }}>
        <Itemsets scope={scope} />
        <Validation />
      </div>
    </>
  );
}
