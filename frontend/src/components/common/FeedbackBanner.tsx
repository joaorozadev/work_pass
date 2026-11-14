import { AlertCircle, CheckCircle2 } from "lucide-react";

export interface FeedbackMessage {
  kind: "success" | "error";
  text: string;
}

interface FeedbackBannerProps {
  feedback: FeedbackMessage | null;
  className?: string;
}

export function FeedbackBanner({ feedback, className = "" }: FeedbackBannerProps) {
  if (!feedback) {
    return null;
  }

  return (
    <div
      role={feedback.kind === "error" ? "alert" : "status"}
      className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-xs ${
        feedback.kind === "success"
          ? "border-emerald-200 bg-emerald-50 text-emerald-900"
          : "border-rose-200 bg-rose-50 text-rose-900"
      } ${className}`.trim()}
    >
      {feedback.kind === "success" ? (
        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
      ) : (
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-700" />
      )}
      <span>{feedback.text}</span>
    </div>
  );
}
