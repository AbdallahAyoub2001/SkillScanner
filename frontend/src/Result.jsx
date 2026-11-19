import React from "react";

export function Result({ result, heading, reset }) {
  return (
    <>
      <div className="report-top">
        <p className="eyebrow">
          {result.name} / {result.file_count} FILES
        </p>
        <h2 ref={heading} tabIndex={-1}>
          Analysis results
        </h2>
      </div>
      <div className={`verdict ${result.label.toLowerCase()}`}>
        <div>
          <span className="eyebrow">CLASSIFICATION</span>
          <strong>{result.label}</strong>
        </div>
        <div className="confidence">
          <strong>
            {result.confidence == null
              ? "—"
              : `${Math.round(result.confidence * 100)}%`}
          </strong>
          <span>
            {result.confidence == null
              ? "Confidence unavailable"
              : "Model confidence"}
          </span>
        </div>
      </div>
      {result.probabilities && (
        <div className="probabilities">
          {Object.entries(result.probabilities).map(([label, value]) => (
            <div key={label}>
              <span>{label}</span>
              <meter
                min="0"
                max="1"
                value={value}
                aria-label={`${label} probability`}
              />
              <span>{(value * 100).toFixed(1)}%</span>
            </div>
          ))}
        </div>
      )}
      <div className="findings">
        <h3>What influenced the result</h3>
        <p>{result.explanation_note}</p>
        {result.features.length > 0 && (
          <div className="feature-table">
            <div className="feature-row table-head">
              <span>TERM</span>
              <span>FOUND IN</span>
              <span>WEIGHT</span>
            </div>
            {result.features.map((f) => (
              <div className="feature-row" key={f.term}>
                <code>{f.term}</code>
                <span>{f.files.join(", ") || "Combined text"}</span>
                <span>{f.contribution.toFixed(3)}</span>
              </div>
            ))}
          </div>
        )}
        <p className="caution">
          A prediction supports your review; it does not certify a skill as
          safe. Confidence is the model’s estimated probability, not a security
          guarantee.
        </p>
      </div>
      <div className="panel-actions">
        <button className="primary" onClick={reset}>
          Inspect another skill <span>↗</span>
        </button>
        <button
          className="text-button"
          onClick={() => {
            const url = URL.createObjectURL(
              new Blob([JSON.stringify(result, null, 2)], {
                type: "application/json",
              }),
            );
            const a = document.createElement("a");
            a.href = url;
            a.download = "skill-report.json";
            a.click();
            setTimeout(() => URL.revokeObjectURL(url), 1000);
          }}
        >
          Download report ↓
        </button>
      </div>
    </>
  );
}
