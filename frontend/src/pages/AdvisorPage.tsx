import React, { useState } from "react";
import { Send } from "lucide-react";
import { api } from "../lib/api";
import { ChatEntry, useApp } from "../context/AppContext";
import { AquaCard } from "../components/AquaCard";
import { EmptyState } from "../components/UI";

const SUGGESTED_PROMPTS = [
  "Which products should I purchase today?",
  "Which products will run out soon?",
  "Where is my money blocked?",
  "Why did sales decrease?",
  "How should I spend ₹10,000?",
  "Which products should I stop purchasing?",
];

export const AdvisorPage: React.FC = () => {
  const { status, addToast, advisorMessages, setAdvisorMessages } = useApp();
  const [question, setQuestion] = useState("");
  const [budgetOverride, setBudgetOverride] = useState<string>("");
  const [loading, setLoading] = useState(false);

  if (!status?.loaded) return <EmptyState />;

  const sendQuestion = async (qText: string) => {
    const trimmed = qText.trim();
    if (!trimmed || loading) return;

    const userMsg: ChatEntry = { id: `u-${Date.now()}`, role: "user", text: trimmed };
    setAdvisorMessages((prev) => [...prev, userMsg]);
    setQuestion("");
    setLoading(true);

    try {
      const bVal = budgetOverride.trim() ? Number(budgetOverride) : undefined;
      const res = await api.advisorChat({
        question: trimmed,
        budget: bVal !== undefined && !Number.isNaN(bVal) ? bVal : undefined,
      });
      const botMsg: ChatEntry = {
        id: `a-${Date.now()}`,
        role: "assistant",
        text: res.summary,
        structured: res,
      };
      setAdvisorMessages((prev) => [...prev, botMsg]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Advisor request failed";
      addToast(msg, "error");
      setAdvisorMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: "assistant",
          text: `Unable to generate advice right now: ${msg}`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      {/* Suggested Prompts */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {SUGGESTED_PROMPTS.map((p) => (
            <button
              key={p}
              type="button"
              disabled={loading}
              onClick={() => sendQuestion(p)}
              className="btn-aqua-secondary px-3.5 py-1.5 text-xs"
            >
              {p}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2 rounded-full border border-[#D3E4F3] bg-[#F7FCFF] px-3 py-1 text-xs">
          <label htmlFor="adv-budget" className="font-medium text-[#627D98]">
            Budget (₹)
          </label>
          <input
            id="adv-budget"
            type="number"
            min={0}
            placeholder="Optional"
            value={budgetOverride}
            onChange={(e) => setBudgetOverride(e.target.value)}
            className="w-20 bg-transparent font-semibold text-[#142E48] tabular-nums focus:outline-none"
          />
        </div>
      </div>

      {/* White Frosted Conversation Surface */}
      <AquaCard variant="frosted" className="flex min-h-[470px] flex-col justify-between p-5">
        <div className="space-y-4 overflow-y-auto max-h-[540px] pr-1">
          {advisorMessages.length === 0 && (
            <div className="py-16 text-center">
              <p className="text-sm font-bold text-[#142E48]">Ask StockIQ about your business</p>
              <p className="mt-1.5 text-xs text-[#627D98]">
                Select a suggested question above or type below. Every answer uses real metrics from your uploaded CSVs.
              </p>
            </div>
          )}

          {advisorMessages.map((m) => (
            <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              {m.role === "user" ? (
                <div
                  className="max-w-lg rounded-2xl px-4 py-2.5 text-xs font-medium text-white shadow-sm"
                  style={{ background: "linear-gradient(135deg, #3195EC 0%, #1559CE 100%)" }}
                >
                  {m.text}
                </div>
              ) : m.structured ? (
                <div className="w-full max-w-2xl rounded-2xl border border-[#D3E4F3] bg-white p-4 space-y-2.5 text-xs shadow-sm">
                  <div className="flex items-center justify-between text-[11px] text-[#627D98]">
                    <span className="font-semibold text-[#1559CE]">
                      {m.structured.source === "gemini" ? m.structured.model_used : "Backend Analysis"}
                    </span>
                    {m.structured.fallback_reason && <span>{m.structured.fallback_reason}</span>}
                  </div>

                  <p className="text-[#142E48] leading-relaxed font-semibold">{m.structured.summary}</p>

                  <div>
                    <p className="font-bold text-[#142E48]">Supporting Evidence</p>
                    <ul className="mt-1 space-y-1 text-[#627D98]">
                      {m.structured.supporting_evidence.map((ev, i) => (
                        <li key={i}>• {ev}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="rounded-xl bg-[#DCEFFF]/60 p-3">
                    <p className="font-bold text-[#1559CE]">Recommended Action</p>
                    <p className="mt-0.5 text-[#142E48]">{m.structured.recommended_action}</p>
                  </div>

                  <div>
                    <p className="font-semibold text-[#627D98]">Risks & Limitations</p>
                    <ul className="mt-1 space-y-0.5 text-[#627D98]">
                      {m.structured.risks_and_limitations.map((r, i) => (
                        <li key={i}>• {r}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              ) : (
                <div className="max-w-lg rounded-2xl border border-[#F6D3D2] bg-white px-4 py-2.5 text-xs text-[#D85A59]">
                  {m.text}
                </div>
              )}
            </div>
          ))}

          {loading && <p className="text-xs font-medium text-[#1559CE]">Analyzing business data...</p>}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuestion(question);
          }}
          className="mt-4 flex items-center gap-2 border-t border-[#D3E4F3] pt-3"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about stockouts, purchase priorities, blocked cash, or sales changes..."
            className="flex-1 rounded-lg border border-[#E2E8F0] bg-white px-3.5 py-2 text-xs text-[#0F172A] focus:border-[#2563EB] focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="btn-aqua-primary inline-flex items-center gap-1.5 px-4 py-2.5 text-xs"
          >
            <Send className="h-3.5 w-3.5" />
            Ask
          </button>
        </form>
      </AquaCard>
    </div>
  );
};
