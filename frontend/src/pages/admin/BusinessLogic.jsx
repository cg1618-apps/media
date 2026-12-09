// Frontend: read-only account of the pipelines' steps.
//
// One slip per topic - post-processing, Sync, Calculate All, Calculate &
// Review and each Data Control action - one numbered line per step, in the
// order the code runs them. The content is data (businessLogicTopics.js);
// this file only numbers and lays it out, so a new topic is an entry in
// that array.
//
// Gated on manage.pipelines (super and admin both hold it), in
// App.jsx's route and in navigation.js's row - the two permission surfaces.
import { Eyebrow, Slip } from "../../components/ui/primitives";
import { BUSINESS_LOGIC_TOPICS } from "./businessLogicTopics";

function StepList({ steps, prefix, testPrefix, nested = false }) {
  return (
    <ol className={nested ? "mt-1.5 space-y-1.5 border-l border-border pl-2" : "space-y-2"}>
      {steps.map((step, i) => {
        const { title, on, steps: inner } = typeof step === "string" ? { title: step } : step;
        const number = prefix ? `${prefix}.${i + 1}` : String(i + 1);
        return (
          <li key={title} data-testid={`${testPrefix}-${number}`} className="flex gap-4">
            <span className="font-mono text-xs text-text-faint pt-0.5 w-8 shrink-0 text-right">
              {number}
            </span>
            <div className="flex-1 min-w-0">
              <div className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
                <span className="text-sm text-text">{title}</span>
                {on && <Eyebrow as="span">{on}</Eyebrow>}
              </div>
              {inner && (
                <StepList steps={inner} prefix={number} testPrefix={testPrefix} nested />
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}

function Topic({ topic }) {
  return (
    <section id={topic.key} data-testid={`topic-${topic.key}`} className="mb-6 scroll-mt-28">
      <Slip title={topic.title}>
        <StepList steps={topic.steps} testPrefix={topic.key} />
      </Slip>
    </section>
  );
}

export default function BusinessLogic({ topics = BUSINESS_LOGIC_TOPICS }) {
  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <header className="mb-6">
        <h1 className="font-display text-2xl font-black text-text">Business Logic</h1>
      </header>

      {topics.map((topic) => (
        <Topic key={topic.key} topic={topic} />
      ))}
    </div>
  );
}
