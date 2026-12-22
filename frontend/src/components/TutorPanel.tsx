import React, { useState } from "react";
import { askTutor, type TutorResponse } from "../services/api";

type TutorPanelProps = {
  userId: number;
  conceptId: number;
  courseId?: number | null;
  misconceptionDetected?: boolean;
};

const LEVEL_LABELS: Record<number, string> = {
  1: "L1 · Leading Question",
  2: "L2 · Prerequisite Hint",
  3: "L3 · Partial Example",
  4: "L4 · Full Explanation",
};

export function TutorPanel({
  userId,
  conceptId,
  courseId = null,
  misconceptionDetected = false,
}: TutorPanelProps) {
  const [question, setQuestion] = useState("");
  const [hintsUsed, setHintsUsed] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reply, setReply] = useState<TutorResponse | null>(null);

  async function sendQuestion(nextHintsUsed: number) {
    const trimmed = question.trim();
    if (!trimmed) return;

    setLoading(true);
    setError(null);
    try {
      const result = await askTutor({
        user_id: userId,
        concept_id: conceptId,
        course_id: courseId,
        question: trimmed,
        hints_used: nextHintsUsed,
        misconception_detected: misconceptionDetected,
      });
      setReply(result);
      setHintsUsed(nextHintsUsed);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reach tutor");
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    sendQuestion(hintsUsed);
  }

  function handleEscalateHint() {
    sendQuestion(hintsUsed + 1);
  }

  return (
    <section
      style={{
        border: "1px solid rgba(255,255,255,0.12)",
        borderRadius: 12,
        padding: 16,
        display: "flex",
        flexDirection: "column",
        gap: 12,
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 8,
        }}
      >
        <h3 style={{ margin: 0, fontSize: 16 }}>AI Tutor</h3>
        {reply && (
          <span
            style={{
              fontSize: 12,
              padding: "3px 8px",
              borderRadius: 999,
              border: "1px solid rgba(255,255,255,0.2)",
              opacity: 0.9,
            }}
          >
            {LEVEL_LABELS[reply.socratic_level] ??
              `L${reply.socratic_level} · ${reply.socratic_level_name}`}
          </span>
        )}
      </div>

      <form onSubmit={handleSubmit} style={{ display: "flex", gap: 8 }}>
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a question about this concept..."
          disabled={loading}
          style={{
            flex: 1,
            padding: "8px 12px",
            borderRadius: 8,
            border: "1px solid rgba(255,255,255,0.2)",
            background: "transparent",
            color: "inherit",
          }}
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          style={{ padding: "8px 14px", borderRadius: 8, cursor: "pointer" }}
        >
          {loading ? "Thinking..." : "Ask"}
        </button>
      </form>

      {error && (
        <p style={{ margin: 0, color: "#f87171", fontSize: 13 }}>{error}</p>
      )}

      {reply && (
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <p style={{ margin: 0, lineHeight: 1.5, whiteSpace: "pre-wrap" }}>
            {reply.response}
          </p>

          {reply.fallback_used && (
            <span style={{ fontSize: 12, opacity: 0.7 }}>
              Deterministic fallback active (LLM server unreachable)
            </span>
          )}

          {reply.retrieved_concepts.length > 0 && (
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              {reply.retrieved_concepts.map((name) => (
                <span
                  key={name}
                  style={{
                    fontSize: 11,
                    padding: "2px 8px",
                    borderRadius: 999,
                    background: "rgba(255,255,255,0.08)",
                  }}
                >
                  {name}
                </span>
              ))}
            </div>
          )}

          {hintsUsed < 3 && (
            <div>
              <button
                type="button"
                onClick={handleEscalateHint}
                disabled={loading || !question.trim()}
                style={{
                  fontSize: 12,
                  padding: "5px 10px",
                  borderRadius: 6,
                  cursor: "pointer",
                }}
              >
                Need another hint ({hintsUsed}/3)
              </button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
